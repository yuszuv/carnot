#!/usr/bin/env python3
"""Find QGIS's Python, start QGIS headless in a throwaway profile, and run a script with it.

Needs: Python 3; importing it, finding QGIS's Python and `run` need nothing else. `env` and `start()` need PyQGIS (QGIS's own
Python). `env --tokens` reads the tokens first in the Python it was started with, which then needs numpy (tokens_io.py).

    qgis_run.py env [--tokens tokens.json]   what this machine has: Python, QGIS, GDAL, PMTiles, the optional tools,
                                             and with --tokens each font the design names that is not installed.
                                             Exit 0; 3 when QGIS is not found.
    qgis_run.py run script.py [args...]      run script.py with QGIS's Python; its exit code is passed on (3: no QGIS)

In a script that runs under QGIS's Python:

    import qgis_run
    app = qgis_run.start()                   # offscreen, own profile in a temp folder, closed at exit
    with qgis_run.messages() as got:         # QGIS's warnings and errors while the block runs
        ...
    qgis_run.tool("mutool")                  # path of an optional command-line tool, or None
    qgis_run.rerun_with_qgis(__file__, sys.argv[1:])   # in a script's __main__: None in QGIS's Python, else its exit code

    qgis_run.render_map(project, extent, 105, 148, 150, "map.png")       # synchronous render of a map extent
    qgis_run.render_layout(project, "A6", "layout.png", 150, "#ffffff")  # a layout page as PNG, on white paper
    qgis_run.check_layers(project)           # ["layer <id>: invalid source", "layer <id>: no features"], [] when fine
    qgis_run.export_pdf(project, "A6", "a6.pdf")     # vector PDF; refuses empty/invalid layers and excluded pages; author ""
    qgis_run.unite_pdfs(["a.pdf", "b.pdf"], "ab.pdf")   # one PDF of both, through pdfunite; False when pdfunite is missing
    qgis_run.pdf_page_sizes("a6.pdf")        # [(width, height)] in pt per page, read from /MediaBox (no QGIS needed)

    raise qgis_run.Stop(1, "error: …")       # the builds of the templates stop with this: an exit code and the lines to say

Which Python is QGIS's: $KANEVAS_QGIS_PYTHON; else the running one if it can import qgis; else, on Linux,
/usr/bin/python3 if that can; on Windows the python-qgis.bat of OSGeo4W or of the QGIS installer (find_qgis_python
lists the places). KANEVAS_NO_QGIS=1 makes all of this say "no QGIS" (the tests use it to try the path without QGIS).

qgis_process, the command-line tool of QGIS, runs in a throwaway profile too, as the caller sets it up:

    subprocess.run([*qgis_run.qgis_process_command(), "run", model, "--", ...], env=qgis_run.disposable_env())

The profile is the part that matters: standalone PyQGIS writes into the user's default QGIS profile, which this
never touches. QGIS 4 reads the profile folder from $QGIS_CUSTOM_CONFIG_PATH (the third argument of QgsApplication
is ignored), so start() sets that before anything imports qgis.core. Every function here that needs qgis calls start()
first and imports qgis lazily, so no code path imports qgis.core before the profile is set.

Maps are rendered synchronously (QgsMapRendererCustomPainterJob.renderSynchronously): the parallel job deadlocks when a
label filter evaluates overlay_intersects(), because its worker thread waits for the main thread, which sits in
waitForFinished().

For a Ruby reader: a `with … as got:` block is `messages { |got| … }` (a context manager is a method that yields);
`Callable` is a lambda or method you can pass in (the parameters of find_qgis_python let a test fake the file system);
`ntpath` is the path module of Windows (`File.join` with backslashes), usable on any system;
`sys.exit(n)` is `exit n`; `raise RuntimeError(...)` is `raise "..."`; `rb"..."` is a regexp over bytes (`/.../n`).
"""
import argparse
import atexit
import contextlib
import glob as globbing
import importlib.util
import ntpath
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import zlib
from collections.abc import Callable, Iterable, Mapping

NO_QGIS_EXIT = 3


class Stop(Exception):
    """A build stops: `code` is the exit code, `lines` what to say (an error line starts with `error:`). The builds of the
    templates (build_project.py, build_tiles.py, build_glyphs.py) raise it and print the lines in their main()."""
    def __init__(self, code: int, *lines: str):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, lines


# Optional command-line tools (E5): a check that needs one skips itself with "not checked: <tool> missing".
# `npx fontnik` is the fallback for build_pbf_glyphs; npx is listed, not fontnik.
OPTIONAL_TOOLS = ("mutool", "gs", "pdffonts", "pdftoppm", "rsvg-convert", "npx", "build_pbf_glyphs",
                  "chromium", "tippecanoe", "pdfunite")
CHROMIUM_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")
CSS_GENERIC_FAMILIES = ("serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif",
                        "ui-monospace", "ui-rounded", "math", "emoji", "fangsong")


# ---------------------------------------------------------------- finding QGIS's Python

def no_qgis(env: Mapping = os.environ) -> bool:
    """True when KANEVAS_NO_QGIS asks to behave as if QGIS were not installed ("", "0" and unset are off). The one place that reads it."""
    return env.get("KANEVAS_NO_QGIS", "") not in ("", "0")


PROBE_TIMEOUT = 180    # s for `import qgis.core` in a fresh process: a machine under load can take more than a minute


def can_import_qgis(python: str) -> bool:
    """Whether `python` (a path) can `import qgis.core`: asked of a fresh process, so nothing of it stays in this one.
    A probe that takes longer than PROBE_TIMEOUT counts as no QGIS."""
    try:
        with tempfile.TemporaryDirectory(prefix="kanevas-probe-") as profile:      # the profile is set before qgis.core is imported, as in start()
            env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QGIS_CUSTOM_CONFIG_PATH": profile}
            return subprocess.run([python, "-c", "import qgis.core"], capture_output=True, timeout=PROBE_TIMEOUT, env=env).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def qgis_version_key(path: str) -> tuple:
    """The version in the `QGIS 4.10` folder of a path as a tuple of integers, so that 4.10 sorts after 4.4 (a text
    sort puts it before). `()` when the path has no such folder."""
    found = re.search(r"QGIS (\d+(?:\.\d+)*)", path)
    return tuple(int(part) for part in found.group(1).split(".")) if found else ()


def windows_candidates(env: Mapping, glob: Callable) -> list:
    """The python-qgis batch files to try on Windows, best first, each once: the OSGeo4W root of the environment,
    C:\\OSGeo4W and C:\\OSGeo4W64, the same three for the LTR (`python-qgis-ltr.bat`), then the QGIS installer's
    `%ProgramFiles%\\QGIS <version>\\bin\\python-qgis*.bat`, the highest version first (a plain one before an LTR one)."""
    roots = [env["OSGEO4W_ROOT"]] if env.get("OSGEO4W_ROOT") else []
    roots += ["C:\\OSGeo4W", "C:\\OSGeo4W64"]
    candidates = [ntpath.join(root, "bin", f"python-qgis{kind}.bat") for kind in ("", "-ltr") for root in roots]
    if env.get("ProgramFiles"):
        installed = sorted(glob(ntpath.join(env["ProgramFiles"], "QGIS *", "bin", "python-qgis*.bat")))
        installed.sort(key=lambda path: path.endswith("-ltr.bat"))
        candidates += sorted(installed, key=qgis_version_key, reverse=True)
    unique = {}
    for path in candidates:
        unique.setdefault(ntpath.normcase(path), path)
    return list(unique.values())


def find_qgis_python(env: Mapping = os.environ, platform: str = sys.platform, exists: Callable = os.path.exists,
                     glob: Callable = globbing.glob, probe: Callable = can_import_qgis,
                     find_spec: Callable = importlib.util.find_spec) -> list | None:
    """The command prefix that starts QGIS's Python (a list, ready for subprocess), or None when QGIS is not found.

    In this order: $KANEVAS_QGIS_PYTHON; the running Python when it can import qgis; on Linux /usr/bin/python3 when
    it can (the QGIS package of Debian, Ubuntu and Arch installs PyQGIS there); on Windows the first of
    windows_candidates() that exists and that `probe` says can import qgis.core. `exists`, `glob`, `probe` and
    `find_spec` are parameters so a test can fake the machine."""
    if no_qgis(env):
        return None
    if env.get("KANEVAS_QGIS_PYTHON"):
        return [env["KANEVAS_QGIS_PYTHON"]]
    if find_spec("qgis"):
        return [sys.executable]
    if platform.startswith("linux") and exists("/usr/bin/python3") and probe("/usr/bin/python3"):
        return ["/usr/bin/python3"]
    if platform == "win32":
        for candidate in windows_candidates(env, glob):
            if exists(candidate) and probe(candidate):
                return [candidate]
    return None


def qgis_available(env: Mapping = os.environ) -> bool:
    """Whether QGIS's Python was found (and KANEVAS_NO_QGIS does not say otherwise)."""
    return find_qgis_python(env) is not None


def missing_message(platform: str = sys.platform) -> str:
    """What to do when QGIS's Python is not found."""
    if platform == "win32":
        return ("QGIS not found (looked for python-qgis.bat in %OSGEO4W_ROOT%, C:\\OSGeo4W, C:\\OSGeo4W64 and "
                "%ProgramFiles%\\QGIS *): install QGIS or set KANEVAS_QGIS_PYTHON to QGIS's python-qgis.bat")
    return "QGIS not found: install QGIS (the package that brings PyQGIS) or set KANEVAS_QGIS_PYTHON to the Python that has it"


def qgis_process_command(env: Mapping = os.environ, platform: str = sys.platform, which: Callable = shutil.which,
                         exists: Callable = os.path.exists) -> list | None:
    """The command prefix that starts `qgis_process`, or None when there is none (or KANEVAS_NO_QGIS says so).

    Linux: `qgis_process` on PATH. Windows: the `qgis_process-qgis.bat` (`-ltr` for an LTR) in the folder of the
    python-qgis*.bat that find_qgis_python gave; failing that `qgis_process` on PATH (an OSGeo4W shell has it). Run it with
    `env=disposable_env()`: qgis_process reads and writes a QGIS profile, and that must not be the user's."""
    if no_qgis(env):
        return None
    if platform == "win32":
        python = (find_qgis_python(env, platform) or [""])[0]
        folder, name = ntpath.split(python)
        neighbour = ntpath.join(folder, name.replace("python-qgis", "qgis_process-qgis", 1))
        if name.startswith("python-qgis") and exists(neighbour):
            return [neighbour]
    found = which("qgis_process")
    return [found] if found else None


REEXEC = "KANEVAS_REEXEC"          # set in the child of rerun_with_qgis (and of build_assets): the guard against a second round


def rerun_with_qgis(script: str, argv: list) -> int | None:
    """For a script that needs QGIS's Python, called first thing in its `__main__`, before it imports numpy or PyQGIS: None when
    this Python is QGIS's; else run `script` again with `argv` in QGIS's Python → its exit code, or NO_QGIS_EXIT (3) after the
    missing_message when there is none, KANEVAS_NO_QGIS is set, or this already is the second round (REEXEC)."""
    if not no_qgis() and importlib.util.find_spec("qgis") is not None:
        return None
    prefix = find_qgis_python()
    if prefix is None or os.environ.get(REEXEC):
        print(missing_message())
        return NO_QGIS_EXIT
    return subprocess.call([*prefix, os.path.abspath(script), *argv], env={**os.environ, REEXEC: "1"})


# ---------------------------------------------------------------- GDAL's PMTiles driver

PMTILES_MISSING = ("PMTiles driver missing: GDAL 3.8 or newer with the PMTiles driver is needed to make the tiles "
                   "(qgis_run.py env shows this machine's GDAL)")


def pmtiles_driver() -> bool:
    """Whether this Python's GDAL (osgeo) has the PMTiles driver; False without osgeo."""
    try:
        from osgeo import ogr
    except ImportError:
        return False
    return ogr.GetDriverByName("PMTiles") is not None


# ---------------------------------------------------------------- optional tools

def tool(name: str, platform: str = sys.platform, which: Callable = shutil.which, env: Mapping = os.environ,
         isfile: Callable = os.path.isfile) -> str | None:
    """The path of an optional command-line tool, or None: on PATH, else ~/.cargo/bin (where `cargo install` puts
    build_pbf_glyphs and that folder is often not on PATH). On Windows `gs` is also tried as gswin64c. `chromium` is
    any of CHROMIUM_NAMES, and on Windows Chrome in %ProgramFiles%."""
    names = list(CHROMIUM_NAMES) if name == "chromium" else [name, "gswin64c"] if name == "gs" and platform == "win32" else [name]
    for candidate in names:
        found = which(candidate)
        if found:
            return found
    if name == "chromium" and platform == "win32" and env.get("ProgramFiles"):
        chrome = ntpath.join(env["ProgramFiles"], "Google", "Chrome", "Application", "chrome.exe")
        if isfile(chrome):
            return chrome
    suffix = ".exe" if platform == "win32" else ""
    cargo = os.path.join(os.path.expanduser("~"), ".cargo", "bin", name + suffix)
    if os.path.isfile(cargo) and os.access(cargo, os.X_OK):
        return cargo
    return None


# ---------------------------------------------------------------- starting QGIS

_app = None


_profiles = []     # the throwaway profiles of this process, for the signal handler


def _end_by_signal(signum, frame) -> None:
    """The handler of SIGTERM and SIGHUP: remove the profiles, then die of the very signal (default action, so a parent sees
    the signal, not an exit code, and no `except SystemExit` or bare `except:` of the code that was running can swallow it)."""
    for profile in _profiles:
        shutil.rmtree(profile, ignore_errors=True)
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def _clean_up_on_signals() -> None:
    """Let a SIGTERM or SIGHUP remove the profile before it ends this process (_end_by_signal). Only for a signal that has no
    handler yet (a caller's own stays), and only in the main thread, where signal.signal works. A SIGKILL cannot be caught."""
    for name in ("SIGTERM", "SIGHUP"):                              # SIGHUP is not on Windows
        number = getattr(signal, name, None)
        try:
            if number is not None and signal.getsignal(number) == signal.SIG_DFL:
                signal.signal(number, _end_by_signal)
        except ValueError:                                          # not the main thread
            return


def disposable_env(profile_dir: str | None = None) -> dict:
    """A copy of the environment that points QGIS at a throwaway profile, for a program of QGIS's that is started as a
    child (`qgis_process`; start() uses it for this process). The profile is `profile_dir`, or a new temp folder that is
    removed at exit, also when a SIGTERM or SIGHUP ends the process (the process then still dies of that signal). Whatever profile the environment names (the user's own)
    is overridden, never touched. $QT_QPA_PLATFORM defaults to offscreen.

    With a new profile, `<profile>/tmp` is also the temp folder of the QGIS that runs in it ($TMPDIR, and $TMP and $TEMP for
    Windows): Qt makes folders there (qt_temp-*) and does not remove them all when QGIS ends, which left tens of thousands in
    /tmp. Here they go with the profile. A given `profile_dir` is the caller's, and so is the temp folder."""
    env = {**os.environ, "QT_QPA_PLATFORM": os.environ.get("QT_QPA_PLATFORM", "offscreen")}
    if profile_dir is None:
        profile_dir = tempfile.mkdtemp(prefix="kanevas-profile-")
        atexit.register(shutil.rmtree, profile_dir, ignore_errors=True)    # after exitQgis in start(): last in, first out
        _profiles.append(profile_dir)
        _clean_up_on_signals()
        temp = os.path.join(profile_dir, "tmp")
        os.mkdir(temp)
        env.update(TMPDIR=temp, TMP=temp, TEMP=temp)
    return {**env, "QGIS_CUSTOM_CONFIG_PATH": profile_dir}


def start(profile_dir: str | None = None):
    """Start QGIS headless once per process and return the QgsApplication; a second call returns the same one.

    The profile is `profile_dir`, or a new temp folder that is removed at exit (disposable_env). $QT_QPA_PLATFORM
    defaults to offscreen. The prefix path is only set from $QGIS_PREFIX_PATH (a Python that finds QGIS does not need it).

    With a new profile this process's $TMPDIR, $TMP and $TEMP point into the profile, so every child started afterwards
    (chromium, tippecanoe, a build command) writes its temp files there too, and they go with the profile. A SIGTERM or
    SIGHUP that arrives during a long QGIS call is handled when Python gets control back, not before."""
    global _app
    if _app is not None:
        return _app
    os.environ.update(disposable_env(profile_dir))     # before qgis.core is imported: QGIS 4 ignores QgsApplication's profile argument
    from qgis.core import QgsApplication
    if os.environ.get("QGIS_PREFIX_PATH"):
        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"], True)
    app = QgsApplication([], False)
    app.initQgis()
    atexit.register(app.exitQgis)        # without it a process that read a GeoPackage can crash on exit
    _app = app
    return app


@contextlib.contextmanager
def messages():
    """Collect QGIS's log messages of level Warning and Critical while the block runs: `with messages() as got:`
    gives a list of "tag: message" strings that fills up as they arrive."""
    from qgis.core import Qgis, QgsApplication
    wanted = (Qgis.MessageLevel.Warning, Qgis.MessageLevel.Critical)
    got = []

    def collect(message, tag, level):
        if level in wanted:
            got.append(f"{tag}: {message}")

    log = QgsApplication.messageLog()
    log.messageReceived[str, str, Qgis.MessageLevel].connect(collect)
    try:
        yield got
    finally:
        log.messageReceived[str, str, Qgis.MessageLevel].disconnect(collect)


# ---------------------------------------------------------------- rendering and exporting

def layout_named(project, name: str):
    """The print layout `name` of the project; RuntimeError when there is none."""
    layout = project.layoutManager().layoutByName(name)
    if layout is None:
        raise RuntimeError(f"no layout {name}")
    return layout


def render_map(project, extent, width_mm: float, height_mm: float, dpi: int, png: str, theme: str | None = None) -> None:
    """Render `extent` of the project to `png`, `width_mm` × `height_mm` at `dpi`, and wait for it (synchronously).

    With `theme` the layers and layer styles of that map theme are drawn, else every checked layer in the layer tree.
    The expression context has the global and the project scope, so `var('tok_…')` project variables resolve.
    RuntimeError when the theme is unknown, the render job reports errors, or the file cannot be written."""
    start()
    from qgis.core import (QgsExpressionContext, QgsExpressionContextUtils, QgsMapRendererCustomPainterJob,
                           QgsMapSettings)
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QImage, QPainter
    settings = QgsMapSettings()
    if theme is None:
        settings.setLayers(project.layerTreeRoot().checkedLayers())
    else:
        themes = project.mapThemeCollection()
        if not themes.hasMapTheme(theme):
            raise RuntimeError(f"no map theme {theme}")
        settings.setLayers(themes.mapThemeVisibleLayers(theme))
        settings.setLayerStyleOverrides(themes.mapThemeStyleOverrides(theme))
    settings.setDestinationCrs(project.crs())
    settings.setTransformContext(project.transformContext())
    settings.setPathResolver(project.pathResolver())
    settings.setExtent(extent)
    settings.setOutputDpi(dpi)
    settings.setOutputSize(QSize(round(width_mm * dpi / 25.4), round(height_mm * dpi / 25.4)))
    context = QgsExpressionContext()
    context.appendScope(QgsExpressionContextUtils.globalScope())
    context.appendScope(QgsExpressionContextUtils.projectScope(project))
    context.appendScope(QgsExpressionContextUtils.mapSettingsScope(settings))
    settings.setExpressionContext(context)
    image = QImage(settings.outputSize(), QImage.Format.Format_ARGB32_Premultiplied)
    image.setDotsPerMeterX(round(dpi / 0.0254))
    image.setDotsPerMeterY(round(dpi / 0.0254))
    image.fill(settings.backgroundColor())
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Synchronous on purpose: the parallel job deadlocks with a label filter that evaluates overlay_intersects()
    job = QgsMapRendererCustomPainterJob(settings, painter)
    job.renderSynchronously()
    painter.end()
    if job.errors():
        raise RuntimeError("; ".join(f"{error.layerID}: {error.message}" for error in job.errors()))
    if not image.save(png):
        raise RuntimeError(f"cannot write {png}")


def atlas_sheets(layout) -> int | None:
    """How many sheets the atlas of `layout` has (0 when it has none), or None when the layout is no atlas."""
    atlas = layout.atlas()
    return atlas.updateFeatures() if atlas.enabled() else None


def render_layout(project, layout_name: str, png: str, dpi: int, background: str | None = None) -> int:
    """Render the layout `layout_name` to `png` at `dpi` (a layout of several pages gets `name_2.png`, … for the later
    pages; an atlas gets the same for each sheet: the layout's page as every sheet shows it). A page without fill (unprinted
    paper) is transparent in the image; `background` ('#rrggbb') lays every page on that colour. The pages are rendered,
    not exported: an export would try to georeference the PNG, which GDAL cannot and says on stderr. → the number of images
    written. RuntimeError when there is no such layout, an atlas has no sheet, or a page cannot be rendered or written."""
    start()
    from qgis.core import QgsLayoutExporter
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor, QImage, QPainter
    layout = layout_named(project, layout_name)
    exporter = QgsLayoutExporter(layout)
    atlas = layout.atlas()
    sheets = atlas_sheets(layout)
    if sheets == 0:
        raise RuntimeError(f"layout {layout_name}: the atlas has no sheet")
    if sheets is not None and not atlas.beginRender():
        raise RuntimeError(f"layout {layout_name}: the atlas cannot start: {atlas.error()}")
    base, suffix = os.path.splitext(png)
    count = layout.pageCollection().pageCount() if sheets is None else sheets
    try:
        for number in range(count):
            path = png if number == 0 else f"{base}_{number + 1}{suffix}"
            if sheets is not None and not atlas.seekTo(number):
                raise RuntimeError(f"layout {layout_name}: sheet {number + 1} could not be prepared: {atlas.error()}")
            page = exporter.renderPageToImage(0 if sheets is not None else number, QSize(), dpi)
            if page.isNull():
                raise RuntimeError(f"layout {layout_name}: page {number + 1} could not be rendered")
            image = QImage(page.size(), QImage.Format.Format_ARGB32)
            image.fill(QColor(background) if background else QColor(0, 0, 0, 0))
            painter = QPainter(image)
            painter.drawImage(0, 0, page)
            painter.end()
            image.setDotsPerMeterX(round(dpi / 0.0254))
            image.setDotsPerMeterY(round(dpi / 0.0254))
            if not image.save(path):
                raise RuntimeError(f"cannot write {path}")
    finally:
        if sheets is not None:
            atlas.endRender()
    return count


def layer_id(layer) -> str:
    """The id a message names a layer by: its `kanevas/layer` custom property when the build set one, else QGIS's own id."""
    return layer.customProperty("kanevas/layer") or layer.id()


def check_layers(project, may_be_empty: Iterable[str] = ()) -> list:
    """What would leave a silent gap in a print: `layer <id>: invalid source` for a layer that did not load, and
    `layer <id>: no features` for a vector layer without features unless its id is in `may_be_empty`. Sorted by id, each
    once (an inset draws a copy of a layer under the same id); an empty list means good."""
    start()
    from qgis.core import QgsVectorLayer
    allowed = set(may_be_empty)
    found = []
    for layer in project.mapLayers().values():
        name = layer_id(layer)
        if not layer.isValid():
            found.append((name, "invalid source"))
        elif isinstance(layer, QgsVectorLayer) and layer.featureCount() == 0 and name not in allowed:
            found.append((name, "no features"))
    return [f"layer {name}: {problem}" for name, problem in sorted(set(found))]


def export_pdf(project, layout_name: str, pdf: str, may_be_empty: Iterable[str] = (), author: str = "") -> None:
    """Export the layout `layout_name` as a vector PDF (nothing rasterised, text as outlines, metadata in).

    Refused with RuntimeError, before anything is written: a layer problem of check_layers (`may_be_empty` is passed on)
    and a page with "exclude from exports" (QGIS reports success for those and writes the PDF without the page). A layout
    with an atlas is exported as one PDF with a page per sheet; an atlas of no sheet is refused too, and so is a PDF whose
    pages are not the sheets (QGIS reports success for that as well).
    The PDF is written beside the target under a temporary name and moved into place only on success, so a failed
    export leaves no partial file; it then gets the mode of any new file (0666 less the umask), not the 0600 of a temporary one.
    The author in the PDF's metadata is `author`: QGIS takes it from the project's metadata, which a new QgsProject fills
    with the login name, so it is set for the export (and the project's own metadata put back after it)."""
    start()
    from qgis.core import Qgis, QgsLayoutExporter
    layout = layout_named(project, layout_name)
    problems = check_layers(project, may_be_empty)
    problems += [f"page {number} is excluded from export"
                 for number, page in enumerate(layout.pageCollection().pages(), 1) if page.excludeFromExports()]
    atlas = layout.atlas()
    sheets = atlas_sheets(layout)
    if sheets == 0:
        problems.append("atlas: no sheet to export")
    if problems:
        raise RuntimeError("; ".join(problems))
    settings = QgsLayoutExporter.PdfExportSettings()
    settings.forceVectorOutput = True
    settings.rasterizeWholeImage = False
    settings.textRenderFormat = Qgis.TextRenderFormat.AlwaysOutlines
    settings.exportMetadata = True
    handle, partial = tempfile.mkstemp(suffix=".pdf", prefix=".kanevas-", dir=os.path.dirname(os.path.abspath(pdf)))
    os.close(handle)
    own = project.metadata()
    metadata = own.clone() if hasattr(own, "clone") else own
    metadata.setAuthor(author)
    project.setMetadata(metadata)
    try:
        if sheets is None:
            result, message = QgsLayoutExporter(layout).exportToPdf(partial, settings), ""
        else:
            result, message = QgsLayoutExporter.exportToPdf(atlas, partial, settings)
        if result != QgsLayoutExporter.ExportResult.Success:
            raise RuntimeError(f"layout {layout_name}: PDF export failed ({result.name}{': ' + message if message else ''})")
        if sheets is not None:
            try:
                pages = len(pdf_page_sizes(partial))
            except ValueError as error:
                raise RuntimeError(f"layout {layout_name}: the atlas PDF cannot be read back: {error}") from None
            if pages != sheets:
                raise RuntimeError(f"layout {layout_name}: the atlas has {sheets} sheets but the PDF has {pages} pages")
        move_into_place(partial, pdf)
    finally:
        project.setMetadata(own)
        if os.path.exists(partial):
            os.remove(partial)


def move_into_place(partial: str, target: str) -> None:
    """Move the finished temporary file `partial` to `target` (replacing it) with the mode of any new file: 0666 less the umask,
    not the 0600 of a temporary one."""
    os.replace(partial, target)
    umask = os.umask(0o022)
    os.umask(umask)
    os.chmod(target, 0o666 & ~umask)


def unite_pdfs(parts: list, pdf: str) -> bool:
    """Join the PDFs `parts`, in their order, into `pdf` with pdfunite (poppler; an atlas: overview, sheets, register) → True.
    False when pdfunite is missing: nothing is written, the caller names it as `not checked`. RuntimeError with pdfunite's first
    line when it fails. As export_pdf does, it writes beside the target under a temporary name and moves the file into place only
    on success, so a failure leaves no partial file."""
    pdfunite = tool("pdfunite")
    if pdfunite is None:
        return False
    handle, partial = tempfile.mkstemp(suffix=".pdf", prefix=".kanevas-", dir=os.path.dirname(os.path.abspath(pdf)))
    os.close(handle)
    try:
        done = subprocess.run([pdfunite, *parts, partial], capture_output=True)
        if done.returncode != 0:
            said = (done.stderr + done.stdout).decode("utf-8", "replace").splitlines()
            raise RuntimeError(f"pdfunite: {next((line.strip() for line in said if line.strip()), f'exit {done.returncode}')}")
        move_into_place(partial, pdf)
    finally:
        if os.path.exists(partial):
            os.remove(partial)
    return True


# ---------------------------------------------------------------- reading a PDF's page sizes (no QGIS)

PDF_OBJECT = re.compile(rb"(\d+)\s+\d+\s+obj\b(.*?)endobj", re.S)
PDF_STREAM = re.compile(rb"stream\r?\n")
PDF_REF = rb"(\d+)\s+\d+\s+R"
PDF_NUMBER = rb"([-+]?[0-9]*\.?[0-9]+)"
PDF_MEDIA_BOX = re.compile(rb"/MediaBox\s*\[\s*" + (PDF_NUMBER + rb"\s+") * 3 + PDF_NUMBER + rb"\s*\]")


def pdf_objects(data: bytes) -> dict:
    """{object number: the object's dictionary text} of a PDF. The data of a stream is left out, except in an object
    stream (PDF 1.5, several objects compressed together), which is unpacked. QGIS 4.4 writes plain PDF 1.4 without
    them; this is for PDFs that went through another tool."""
    objects = {}
    for match in PDF_OBJECT.finditer(data):
        number, body = int(match.group(1)), match.group(2)
        stream = PDF_STREAM.search(body)
        head = body[:stream.start()] if stream else body
        objects[number] = head
        if stream and re.search(rb"/Type\s*/ObjStm\b", head):
            packed = body[stream.end():]
            raw = zlib.decompressobj().decompress(packed) if b"/FlateDecode" in head else packed
            count, first = (int(re.search(rb"/" + key + rb"\s+(\d+)", head).group(1)) for key in (b"N", b"First"))
            numbers = raw[:first].split()
            offsets = [int(offset) for offset in numbers[1:2 * count:2]] + [len(raw) - first]
            for index in range(count):
                objects[int(numbers[2 * index])] = raw[first + offsets[index]:first + offsets[index + 1]]
    return objects


def pdf_page_sizes(pdf: str) -> list:
    """The (width, height) in pt of every page, in page order, from /MediaBox (inherited from the page tree when the
    page has none). Pure Python: QGIS is not needed. ValueError when the file is no PDF or a page has no /MediaBox.

    QGIS 4.4 writes the MediaBox in whole points (A6 as 297 × 420, not 297.64 × 419.53)."""
    with open(pdf, "rb") as f:
        data = f.read()
    if b"%PDF-" not in data[:1024]:
        raise ValueError(f"{pdf}: not a PDF")
    objects = pdf_objects(data)
    is_page = lambda head: re.search(rb"/Type\s*/Page(?![A-Za-z])", head) is not None      # noqa: E731  (not /Pages)

    def media_box(number: int, seen: tuple = ()) -> tuple:
        head = objects.get(number, b"")
        box = PDF_MEDIA_BOX.search(head)
        if box:
            x0, y0, x1, y1 = (float(value) for value in box.groups())
            return (abs(x1 - x0), abs(y1 - y0))
        parent = re.search(rb"/Parent\s+" + PDF_REF, head)
        if parent and int(parent.group(1)) not in seen + (number,):
            return media_box(int(parent.group(1)), seen + (number,))
        raise ValueError(f"{pdf}: page object {seen[0] if seen else number} has no /MediaBox")

    def pages_below(number: int, seen: tuple = ()) -> list:
        head = objects.get(number, b"")
        if is_page(head):
            return [number]
        kids = re.search(rb"/Kids\s*\[(.*?)\]", head, re.S)
        if not kids or number in seen:
            return []
        return [page for kid in re.findall(PDF_REF, kids.group(1)) for page in pages_below(int(kid), seen + (number,))]

    catalog = next((head for head in objects.values() if re.search(rb"/Type\s*/Catalog\b", head)), b"")
    root = re.search(rb"/Pages\s+" + PDF_REF, catalog)
    pages = pages_below(int(root.group(1))) if root else []
    if not pages:                                   # no readable page tree: the pages in the order of their numbers
        pages = sorted(number for number, head in objects.items() if is_page(head))
    if not pages:
        raise ValueError(f"{pdf}: no pages")
    return [media_box(number) for number in pages]


# ---------------------------------------------------------------- the commands

def first_family(token: dict) -> str | None:
    """The family QGIS draws a typography token in: the first non-generic one of its fontFamily stack, or None.
    QGIS uses one family and has no CSS fallback, so the later ones of a stack are never looked up."""
    value = token.get("$value")
    families = value.get("fontFamily") if isinstance(value, dict) else None
    stack = [families] if isinstance(families, str) else families if isinstance(families, list) else []
    return next((f for f in stack if isinstance(f, str) and f.lower() not in CSS_GENERIC_FAMILIES), None)


WEIGHT_NAMES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "Semibold",
                700: "Bold", 800: "ExtraBold", 900: "Black"}
WEIGHT_BY_NAME = {name.lower(): weight for weight, name in WEIGHT_NAMES.items()} | {"normal": 400, "regular": 400, "demibold": 600}


def font_weight(value) -> int:
    """The weight of a typography token (a number, or a word like "bold") as the nearest of 100 … 900; a word that is no
    weight reads as 400. QGIS and the MapLibre font names know these nine steps only."""
    weight = WEIGHT_BY_NAME.get(value.strip().lower(), 400) if isinstance(value, str) else value
    return min(WEIGHT_NAMES, key=lambda known: abs(known - weight))


def font_families(T) -> list:
    """The fonts the design names: first_family of every typography token, once, in order."""
    found = []
    for token in T.design("typography").values():
        first = first_family(token)
        if first is not None and first not in found:
            found.append(first)
    return found


def installed_families() -> set:
    from qgis.PyQt.QtGui import QFontDatabase
    return {family.casefold() for family in QFontDatabase.families()}


def command_env(tokens_path: str | None, here: bool) -> int:
    """Print what this machine has. Without --here the report is made by QGIS's Python (this one may be another)."""
    T = None
    if tokens_path:
        import tokens_io
        try:
            T = tokens_io.load(tokens_path)
        except (OSError, ValueError) as error:       # json.JSONDecodeError is a ValueError
            print(f"cannot read {tokens_path}: {error}")
            return 2
    prefix = find_qgis_python()
    if prefix is None:
        print(missing_message())
        return NO_QGIS_EXIT
    if not here and prefix != [sys.executable]:
        return subprocess.call([*prefix, os.path.abspath(__file__), "env", "--here", *(["--tokens", tokens_path] if tokens_path else [])])
    try:
        start()                                  # sets the profile and platform before qgis.core and osgeo are imported
        from qgis.core import Qgis
        from osgeo import gdal, ogr
    except ImportError as error:
        print(f"{missing_message()} ({error})")
        return NO_QGIS_EXIT
    print(f"python: {sys.executable} ({sys.version.split()[0]})")
    print(f"QGIS: {Qgis.version()}")
    print(f"GDAL: {gdal.VersionInfo('RELEASE_NAME')}")
    print(f"PMTiles driver: {'yes' if pmtiles_driver() else 'no'}")
    if not pmtiles_driver():
        print(f"  {PMTILES_MISSING}")
    for name in OPTIONAL_TOOLS:
        print(f"tool {name}: {tool(name) or 'missing'}")
    if T is not None:
        known = installed_families()
        for family in font_families(T):
            if family.casefold() not in known:
                print(f"missing font: {family}")
    return 0


def command_run(script: str, args: list) -> int:
    prefix = find_qgis_python()
    if prefix is None:
        print(missing_message(), file=sys.stderr)
        return NO_QGIS_EXIT
    return subprocess.call([*prefix, script, *args])


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(prog="qgis_run.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    env_parser = commands.add_parser("env", help="report Python, QGIS, GDAL, optional tools and missing fonts")
    env_parser.add_argument("--tokens", help="tokens.json whose typography fonts are checked")
    env_parser.add_argument("--here", action="store_true", help=argparse.SUPPRESS)    # this Python is QGIS's: do not look further
    run_parser = commands.add_parser("run", help="run a script with QGIS's Python")
    run_parser.add_argument("script")
    run_parser.add_argument("args", nargs=argparse.REMAINDER)
    options = parser.parse_args(argv)
    if options.command == "env":
        return command_env(options.tokens, options.here)
    return command_run(options.script, options.args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
