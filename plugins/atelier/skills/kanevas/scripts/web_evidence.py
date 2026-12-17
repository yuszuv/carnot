#!/usr/bin/env python3
"""Take screenshots of a kanevas web map with headless Chromium at three zoom levels, as evidence that the map really draws:
the web counterpart of the printed test sheet.

Needs: QGIS's Python (QImage reads the pictures, osgeo turns the extent into WGS84, PyYAML reads data-sources.yaml) and
Chromium or Chrome (qgis_run.tool("chromium")). Without Chromium nothing is checked: the line `not checked: chromium missing`,
exit 0.

    web_evidence.py <web project folder> [--zoom Z …]          (make evidence, from the project folder)

    import web_evidence
    web_evidence.run("web")                       # the exit code; lines go to `log` (default print)
    web_evidence.looks_drawn("web/evidence/z14.png")   # True when the picture holds a drawn map
    web_evidence.center([400000, 5800000, 406000, 5804000], "EPSG:25833")   # (lat, lon) of the middle of the extent

The project is the folder that scaffold.py --template web-map made. The zooms are the lowest, the middle ((min + max) // 2) and
the highest of PRODUCT_ZOOM in its build_tiles.py ("zoom 12 to 16" gives 12, 14, 16), or those of --zoom. Every picture is
centred on project.extent of its data-sources.yaml, turned into WGS84. The project's own serve.py (loaded from the project
folder) serves the project on 127.0.0.1 with a free port, in a thread of this process; the viewer index.html takes the view
from the address (`hash: true`): http://127.0.0.1:<port>/#<zoom>/<lat>/<lon>. Chromium runs once per zoom with CHROMIUM_FLAGS:
headless, WebGL in software (SwiftShader), 1200 x 800 px, a virtual time budget of 15 s for the tiles to load, and
--run-all-compositor-stages-before-draw, without which the screenshot raced the tiles (a blank map now and then).
Chromium never sees the user's browser profile: it gets a throwaway --user-data-dir in the temp folder, removed afterwards, and
(not on Windows) HOME and the XDG folders inside it (chromium_env), so it touches nothing under the user's home, not even ~/.pki.
A Chromium that gives no picture within CHROMIUM_TIMEOUT seconds is killed with all its helper processes, and so is anything it
leaves running after it exits; the server is shut down at the end, also after an error.

A picture counts as drawn (looks_drawn) when it has more than MIN_BYTES bytes (a blank map compresses to about 10 000) and a
sample of 50 x 50 pixels, spread evenly over the picture inside a margin of MARGIN_PX (where the viewer's controls and its error
line sit), has at least MIN_COLOURS colours.

Output: evidence/z<zoom>.png per zoom (an older picture of that zoom is removed first, so it never counts) and
evidence/evidence.md, the pictures with their verdicts. One line per zoom, `z14: evidence/z14.png drawn (73723 bytes, 31 colours)`
or `… looks blank (…)`, then `wrote evidence/evidence.md: <n> of <m> drawn`. For the proof folder over commits:
`andruck.py --build "cd web && make web evidence" --png web/evidence/z<middle>.png …` (the web map's README.md).

Exit 0 when every picture is drawn, and without Chromium or with one that cannot be started (`not checked`); 1 when a picture
looks blank, Chromium fails or hangs (`error: z<zoom>: …`, the other zooms are not tried), the tiles, the libraries or the style
are missing (`error: … missing: run make tiles|vendor|style`), a file of the project is missing (data-sources.yaml,
build_tiles.py, serve.py, index.html), index.html has no `hash: true` (an older viewer: every zoom would give the same picture),
the extent is missing or no four numbers, project.crs is no CRS GDAL knows, serve.py cannot serve, or PRODUCT_ZOOM holds no
zoom range and no --zoom is given; 2 when data-sources.yaml cannot be read; 3 without QGIS. A profile folder that cannot be
removed (on Windows a helper may still hold it) is named in a `not removed:` line.

For a Ruby reader: `threading.Thread(target=httpd.serve_forever)` is `Thread.new { server.start }`; `try: … finally:` is
`begin … ensure`; `importlib.util.spec_from_file_location` loads a Python file by its path, like `load "serve.rb"`;
`subprocess.Popen(…).communicate(timeout=…)` is `Open3.capture3` with a `Timeout`; `os.killpg` is `Process.kill("KILL", -pgid)`;
`ast.parse` reads Python source into a tree without running it, like `Ripper.sexp`; `tuple(dict.fromkeys(xs))` is `xs.uniq`.
"""
import argparse
import ast
import glob
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only until QGIS starts)

CHROMIUM_FLAGS = ("--headless=new", "--disable-gpu", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
                  "--window-size=1200,800", "--virtual-time-budget=15000",
                  "--run-all-compositor-stages-before-draw")     # without it the screenshot can come before the tiles are drawn
CHROMIUM_TIMEOUT = 120               # s for one screenshot; a hanging Chromium is killed after it
REAP_TIMEOUT = 5                     # s to collect a killed Chromium
MIN_BYTES = 20000                    # a picture of a blank map compresses to about 10 000 bytes
MIN_COLOURS = 8                      # in the sample
SAMPLE = 50                          # the sample is SAMPLE x SAMPLE pixels, spread over the picture
MARGIN_PX = 100                      # the sample keeps off the edges: the viewer's controls and its error line sit there
OUT = "evidence"
REPORT = "evidence.md"
PROJECT_FILES = ("data-sources.yaml", "build_tiles.py", "serve.py", "index.html")    # what scaffold.py --template web-map writes
NOT_PLAIN = object()                 # product_zoom_text: PRODUCT_ZOOM is set to something that is no plain string
HASH = re.compile(r"\bhash\s*:\s*true\b")   # the map option that makes the viewer take its view from the address
NEEDED = (("vendor", ("vendor/maplibre-gl.js", "vendor/pmtiles.js")),      # make target, the files it makes, in the order of make web
          ("style", ("design/build/maplibre-style.json",)),
          ("tiles", ("tiles/*.pmtiles",)))


def product_zooms(project: str) -> tuple | None:
    """The zooms of the evidence from PRODUCT_ZOOM of the project's build_tiles.py: (min, (min + max) // 2, max) without
    doubles; None when it is no zoom range like "zoom 12 to 16"."""
    import web_style
    low_high = web_style.zoom_range(product_zoom_text(project))
    if low_high is None:
        return None
    low, high = low_high
    return tuple(dict.fromkeys((low, (low + high) // 2, high)))


def product_zoom_text(project: str):
    """The value of PRODUCT_ZOOM in the project's build_tiles.py, read without running the file (`PRODUCT_ZOOM = "…"`, also
    with a type annotation): None when there is none (also when the file is no Python), NOT_PLAIN when it is set to anything
    but a plain string (an expression, a name)."""
    with open(os.path.join(project, "build_tiles.py"), encoding="utf-8") as f:
        try:
            tree = ast.parse(f.read())
        except SyntaxError:
            return None
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(target, ast.Name) and target.id == "PRODUCT_ZOOM" for target in targets):
            plain = isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
            return node.value.value if plain else NOT_PLAIN
    return None


def zoom_problem(project: str) -> str:
    """Why PRODUCT_ZOOM of the project's build_tiles.py gives no zooms, in words."""
    text = product_zoom_text(project)
    if text is None:
        return "no PRODUCT_ZOOM in build_tiles.py"
    if text is NOT_PLAIN:
        return 'PRODUCT_ZOOM in build_tiles.py is no plain string like "zoom 12 to 16"'
    return f"no zoom range in PRODUCT_ZOOM of build_tiles.py ({text!r})"


def center(extent: list, crs: str) -> tuple:
    """(lat, lon) in WGS84 of the middle of `extent` ([xmin, ymin, xmax, ymax] in `crs`)."""
    from osgeo import osr
    osr.UseExceptions()
    source, wgs84 = osr.SpatialReference(), osr.SpatialReference()
    source.SetFromUserInput(crs)
    wgs84.ImportFromEPSG(4326)
    for ref in (source, wgs84):
        ref.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)    # x = easting / longitude, whatever the CRS says
    xmin, ymin, xmax, ymax = extent
    lon, lat, _ = osr.CoordinateTransformation(source, wgs84).TransformPoint((xmin + xmax) / 2, (ymin + ymax) / 2)
    return lat, lon


def view_url(port: int, zoom: int, lat: float, lon: float) -> str:
    """The viewer's address with the view in the hash, as MapLibre reads it (`hash: true`): #zoom/lat/lon."""
    return f"http://127.0.0.1:{port}/#{zoom}/{lat:.6f}/{lon:.6f}"


def chromium_command(chromium: str, url: str, png: str, profile: str) -> list:
    """The Chromium call that writes a screenshot of `url` to `png`, with the throwaway profile folder `profile`."""
    return [chromium, *CHROMIUM_FLAGS, f"--screenshot={png}", f"--user-data-dir={profile}", url]


def chromium_env(profile: str, environ: dict = None, platform: str = None) -> dict:
    """The environment of Chromium: this one, with HOME and the XDG folders inside the throwaway profile folder `profile`
    (Chromium opens ~/.pki/nssdb and the XDG folders whatever --user-data-dir says). On Windows nothing changes: Chromium keeps
    all of it in --user-data-dir there."""
    environ = dict(os.environ if environ is None else environ)
    if (platform or sys.platform) == "win32":
        return environ
    return {**environ, "HOME": os.path.join(profile, "home"), "XDG_CONFIG_HOME": os.path.join(profile, "config"),
            "XDG_CACHE_HOME": os.path.join(profile, "cache"), "XDG_DATA_HOME": os.path.join(profile, "data")}


def stop_group(process) -> None:
    """Kill the process group of `process` (Chromium and its helpers); on Windows its process tree (taskkill /T), so no
    helper keeps the profile folder locked."""
    if os.name != "posix":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
        process.kill()
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):     # the group is gone already
        pass


def screenshot(command: list, timeout: float, env: dict = None) -> str | None:
    """Run Chromium (`command`, in the environment `env`, default this one) → None when it ended well, else what went wrong.
    Its process group is killed at the end either way, so no helper process outlives it. OSError when Chromium cannot be
    started at all."""
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env,
                               **({"start_new_session": True} if os.name == "posix" else {}))
    try:
        _, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_group(process)
        try:
            process.communicate(timeout=REAP_TIMEOUT)   # a helper outside the group may hold the pipe: never wait for it long
        except subprocess.TimeoutExpired:
            pass
        return f"chromium gave no picture within {timeout:g} s"
    finally:
        stop_group(process)
    if process.returncode != 0:
        last = next((line for line in reversed(err.decode("utf-8", "replace").splitlines()) if line.strip()), "")
        return f"chromium failed (exit {process.returncode}): {last.strip()}"
    return None


def measure(png: str) -> tuple:
    """(bytes, colours) of a picture: its file size and the number of colours of its sample (see the module docstring);
    (0, 0) when there is no file, (bytes, 0) when QImage cannot read it."""
    if not os.path.isfile(png):
        return 0, 0
    size = os.path.getsize(png)
    qgis_run.start()
    from qgis.PyQt.QtGui import QImage
    image = QImage(png)
    if image.isNull():
        return size, 0
    width, height = image.width(), image.height()
    margin = MARGIN_PX if min(width, height) > 2 * MARGIN_PX + SAMPLE else 0

    def spread(length: int) -> list:
        return [margin + (length - 2 * margin - 1) * i // (SAMPLE - 1) for i in range(SAMPLE)]

    return size, len({image.pixel(x, y) for x in spread(width) for y in spread(height)})


def looks_drawn(png: str) -> bool:
    """True when the picture at `png` holds a drawn map: more than MIN_BYTES bytes and at least MIN_COLOURS colours in its sample."""
    size, colours = measure(png)
    return size > MIN_BYTES and colours >= MIN_COLOURS


def verdict(size: int, colours: int) -> str:
    counted = f"{size} bytes, {colours} colour{'' if colours == 1 else 's'}"
    if size > MIN_BYTES and colours >= MIN_COLOURS:
        return f"drawn ({counted})"
    return f"looks blank ({counted}; a drawn map has more than {MIN_BYTES} bytes and {MIN_COLOURS} colours)"


def missing_inputs(project: str) -> list:
    """`error: … missing: run make <target>` for each make target whose files the evidence needs and the project lacks."""
    lines = []
    for target, files in NEEDED:
        missing = [file for file in files if not glob.glob(os.path.join(glob.escape(project), *file.split("/")))]
        if missing:
            lines.append(f"error: {', '.join(missing)} missing: run make {target}")
    return lines


def remove_profile(profile: str, log) -> None:
    """Remove Chromium's throwaway profile folder; a line names it when that fails (a helper may still hold a file)."""
    shutil.rmtree(profile, ignore_errors=True)
    if os.path.exists(profile):
        log(f"not removed: the Chromium profile {profile} (a Chromium process may still use it): remove it by hand")


def load_serve(project: str):
    """The project's own serve.py as a module (the project may have changed it)."""
    spec = importlib.util.spec_from_file_location("kanevas_project_serve", os.path.join(project, "serve.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_report(path: str, name: str, lat: float, lon: float, results: list) -> None:
    """evidence.md: how the pictures were taken, and per zoom the picture and its verdict."""
    rows = "".join(f"| {zoom} | ![zoom {zoom}](z{zoom}.png) | {said} |\n" for zoom, said in results)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# Evidence of the web map {name}\n\n"
                f"Taken by kanevas web_evidence.py: the viewer `index.html`, served by `serve.py` on 127.0.0.1, in headless Chromium "
                f"with WebGL in software, 1200 x 800 px, centred on `project.extent` of `data-sources.yaml` "
                f"({lat:.6f}, {lon:.6f} in WGS84). A picture counts as drawn when it has more than {MIN_BYTES} bytes and a sample "
                f"of {SAMPLE} x {SAMPLE} pixels has at least {MIN_COLOURS} colours.\n\n"
                f"| zoom | picture | verdict |\n|---:|---|---|\n{rows}")


def run(project: str, *, zooms: tuple | None = None, log=print) -> int:
    """Take the evidence of the web project in the folder `project` → the exit code (see the module docstring)."""
    import datasources
    import tokens_io
    import yaml                              # datasources.py has stopped with a message already when PyYAML is missing
    project = os.path.abspath(project)
    missing = [file for file in PROJECT_FILES if not os.path.isfile(os.path.join(project, file))]
    if missing:
        log(f"error: {', '.join(missing)} missing: {project} is no web map of kanevas (scaffold.py --template web-map)")
        return 1
    with open(os.path.join(project, "index.html"), encoding="utf-8", errors="replace") as f:
        if not HASH.search(f.read()):
            log("error: index.html has no hash: true in its map options, so it ignores the view in the address and every zoom "
                "would show the same picture: add hash: true to the options of new maplibregl.Map, or copy index.html from "
                "kanevas's templates/web-map")
            return 1
    try:
        ds = datasources.load(os.path.join(project, "data-sources.yaml"))
    except SystemExit as stop:                                   # load() says "not a data-sources.yaml" this way
        log(f"cannot read data-sources.yaml: {stop.code}")
        return 2
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        log(f"cannot read data-sources.yaml: {getattr(error, 'strerror', None) or error}")
        return 2
    meta = ds.get("project") if isinstance(ds.get("project"), dict) else {}
    extent = meta.get("extent")
    if not (isinstance(extent, list) and len(extent) == 4 and all(map(tokens_io.is_number, extent))):
        log("error: no project.extent in data-sources.yaml: the pictures are centred on it")
        return 1
    if zooms is None:
        zooms = product_zooms(project)
        if zooms is None:
            log(f"error: {zoom_problem(project)}: give the zooms with --zoom")
            return 1
    missing = missing_inputs(project)
    for line in missing:
        log(line)
    if missing:
        return 1
    chromium = qgis_run.tool("chromium")
    if chromium is None:
        log("not checked: chromium missing")
        return 0
    crs = meta.get("crs") or "EPSG:4326"
    try:
        lat, lon = center(extent, crs)
    except RuntimeError as error:                    # osr: a CRS that GDAL does not know
        log(f"error: project.crs {crs!r} of data-sources.yaml is no CRS GDAL knows: {error}")
        return 1
    out = os.path.join(project, OUT)
    os.makedirs(out, exist_ok=True)
    for old in [REPORT, *(f"z{zoom}.png" for zoom in zooms)]:
        if os.path.exists(os.path.join(out, old)):
            os.remove(os.path.join(out, old))
    httpd = server = profile = None
    try:
        try:
            httpd = load_serve(project).make_server(0, project)
        except Exception as error:                   # the project's own serve.py: broken, or no port to bind
            log(f"error: serve.py cannot serve the project: {type(error).__name__}: {error}")
            return 1
        server = threading.Thread(target=httpd.serve_forever, daemon=True)
        server.start()
        profile = tempfile.mkdtemp(prefix="kanevas-chromium-")
        env = chromium_env(profile)
        os.makedirs(env.get("HOME", profile), exist_ok=True)
        for zoom in zooms:
            url = view_url(httpd.server_address[1], zoom, lat, lon)
            try:
                failed = screenshot(chromium_command(chromium, url, os.path.join(out, f"z{zoom}.png"), profile), CHROMIUM_TIMEOUT, env)
            except OSError as error:                 # found on PATH, but it cannot be started: as good as missing
                log(f"not checked: chromium missing (cannot start {chromium}: {error.strerror or error})")
                return 0
            if failed:
                log(f"error: z{zoom}: {failed}")
                return 1
    finally:
        if server is not None:                       # shutdown() waits for serve_forever: only when it runs
            httpd.shutdown()
            server.join()
        if httpd is not None:
            httpd.server_close()
        if profile is not None:
            remove_profile(profile, log)
    results, drawn = [], 0
    for zoom in zooms:                       # QGIS (for QImage) starts only now, after Chromium is gone: one heavy process at a time
        size, colours = measure(os.path.join(out, f"z{zoom}.png"))
        said = verdict(size, colours)
        drawn += said.startswith("drawn")
        results.append((zoom, said))
        log(f"z{zoom}: {OUT}/z{zoom}.png {said}")
    write_report(os.path.join(out, REPORT), meta.get("name") or os.path.basename(project), lat, lon, results)
    log(f"wrote {OUT}/{REPORT}: {drawn} of {len(zooms)} drawn")
    return 0 if drawn == len(zooms) else 1


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Screenshots of a kanevas web map with headless Chromium at three zoom levels.")
    parser.add_argument("project", help="the web project folder (holds data-sources.yaml, build_tiles.py, serve.py, index.html)")
    parser.add_argument("--zoom", type=int, action="append", help="a zoom to take (repeat it); default: min, middle, max of PRODUCT_ZOOM")
    args = parser.parse_args(argv)
    code = qgis_run.rerun_with_qgis(__file__, sys.argv[1:] if argv is None else argv)
    if code is not None:
        return code
    return run(args.project, zooms=tuple(args.zoom) if args.zoom else None)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
