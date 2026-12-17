"""web_evidence.py: screenshots of a web map with headless Chromium at three zoom levels, as evidence that the map draws.

Run: python3 -m unittest tests.test_web_evidence -v   (from the skill folder)

The unit tests need no browser: a project of empty stand-in files, and a fake `chromium` (a shell script first on PATH) that
copies a prepared PNG to the path of --screenshot and writes its arguments to a log. The PNGs are written here byte by byte
(zlib and struct), so no image library is needed to make them; reading them is QImage's job, in a QGIS subprocess.
The end-to-end test (`make e2e`, or KANEVAS_E2E=1) builds the mini web project in /tmp the way a user does, with `make vendor`
(the pinned and checksummed libraries from the network: it skips itself when that fails), `make style`, `make tiles`,
`make glyphs`, and then runs `make evidence` with the real Chromium. Everything is written to /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `mock.patch.object(qgis_run, "tool")` stubs a
method for a block; `struct.pack(">I", n)` is `[n].pack("N")`; `random.Random(1)` is `Random.new(1)`.
"""
import os
import random
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, SCRIPTS, needs_qgis, run_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_scaffold  # noqa: E402
import web_evidence  # noqa: E402

TEMPLATE = os.path.join(SCRIPTS, "..", "templates", "web-map")
E2E = os.environ.get("KANEVAS_E2E", "") not in ("", "0")
VENDOR_HOST = "cdn.jsdelivr.net"                 # where vendor/fetch.sh downloads from (its CDN default)
OFFLINE = ("Could not resolve host", "Failed to connect", "Connection timed out", "Network is unreachable")   # curl's words for no net
posix_only = unittest.skipUnless(os.name == "posix", "the fake chromium is a shell script")


def write(path: str, content, mode: str = "w") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8", "newline": "\n"})) as f:
        f.write(content)


def png(path: str, pixel, width: int = 1200, height: int = 800) -> str:
    """Write an RGB PNG whose pixel (x, y) has the colour pixel(x, y) → (r, g, b); returns the path."""
    rows = b"".join(b"\x00" + bytes(value for x in range(width) for value in pixel(x, y)) for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    write(path, b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
          + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""), "wb")
    return path


def blank_png(path: str) -> str:
    """One colour all over: what Chromium shows when the map did not draw."""
    return png(path, lambda x, y: (242, 239, 229))


def two_colour_png(path: str) -> str:
    """Noise of two colours: large enough as a file, but no map."""
    rng = random.Random(1)
    return png(path, lambda x, y: (0, 0, 0) if rng.random() < 0.5 else (255, 255, 255))


def drawn_png(path: str) -> str:
    """Many colours spread over the picture, as a drawn map has them."""
    rng = random.Random(2)
    palette = [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(40)]
    return png(path, lambda x, y: palette[rng.randrange(len(palette))])


def fake_project(folder: str, name: str = "Mini", tiles: bool = True, vendor: bool = True, style: bool = True,
                 zoom: str = "zoom 12 to 16") -> str:
    """A web project of stand-in files: the mini data-sources.yaml (project.name `name`), build_tiles.py with PRODUCT_ZOOM
    `zoom`, the template's serve.py and index.html, and empty files for the tiles, the libraries and the style."""
    with open(os.path.join(test_scaffold.MINI, "data-sources.yaml"), encoding="utf-8") as f:
        write(os.path.join(folder, "data-sources.yaml"), f.read().replace("  name: Mini\n", f"  name: {name}\n"))
    write(os.path.join(folder, "build_tiles.py"), f'"""The tiles."""\nPRODUCT_ZOOM = "{zoom}"                   # the scale of the product\n')
    for file in ("serve.py", "index.html"):
        shutil.copy(os.path.join(TEMPLATE, file), os.path.join(folder, file))
    if tiles:
        write(os.path.join(folder, "tiles", f"{name}.pmtiles"), b"PMTiles", "wb")
    if vendor:
        write(os.path.join(folder, "vendor", "maplibre-gl.js"), "")
        write(os.path.join(folder, "vendor", "pmtiles.js"), "")
    if style:
        write(os.path.join(folder, "design", "build", "maplibre-style.json"), "{}\n")
    return folder


FAKE_CHROMIUM = r"""#!/bin/sh
# a stand-in for chromium: logs its arguments, says whether its profile folder exists, copies a PNG to --screenshot
out=""; profile=""
for arg in "$@"; do
  case "$arg" in
    --screenshot=*) out="${arg#--screenshot=}" ;;
    --user-data-dir=*) profile="${arg#--user-data-dir=}" ;;
  esac
done
echo "$*" >> "$FAKE_LOG"
if [ -d "$profile" ]; then echo "profile there: $profile" >> "$FAKE_LOG"; fi
echo "home: $HOME" >> "$FAKE_LOG"
if [ -n "$FAKE_SLEEP" ]; then echo "pid $$" >> "$FAKE_LOG"; sleep "$FAKE_SLEEP"; fi
case "$*" in
  *"#$FAKE_BLANK_ZOOM/"*) cp "$FAKE_BLANK" "$out" ;;
  *) cp "$FAKE_DRAWN" "$out" ;;
esac
"""


def fake_chromium(folder: str) -> str:
    """A folder with the executable fake `chromium` in it, to go first on PATH."""
    path = os.path.join(folder, "chromium")
    write(path, FAKE_CHROMIUM)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return folder


# Runs web_evidence.run in QGIS's Python → its lines, then `exit <code>`. argv[1] is the project, argv[2] the timeout (s)
RUN = r'''
import sys
import web_evidence
web_evidence.CHROMIUM_TIMEOUT = float(sys.argv[2])
code = web_evidence.run(sys.argv[1])
print("exit", code)
'''


class ZoomAndCentreTest(unittest.TestCase):
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_center_of_extent_in_wgs84(self):
        lat, lon = web_evidence.center([400000, 5800000, 406000, 5804000], "EPSG:25833")
        self.assertAlmostEqual(lat, 52.35969, places=4)          # (403000, 5802000) in UTM 33N: west of its meridian 15° E
        self.assertAlmostEqual(lon, 13.57557, places=4)

    def test_the_zooms_are_the_lowest_the_middle_and_the_highest_of_the_product(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text, zooms in (("zoom 12 to 16", (12, 14, 16)), ("zoom 13 to 16", (13, 14, 16)), ("zoom 15 to 16", (15, 16)),
                                ("zoom 15 to 15", (15,)), ("1:25000", None)):
                with self.subTest(text=text):
                    write(os.path.join(tmp, "build_tiles.py"), f'PRODUCT_ZOOM = "{text}"         # the scale of the product\n')
                    self.assertEqual(web_evidence.product_zooms(tmp), zooms)
            write(os.path.join(tmp, "build_tiles.py"), 'PRODUCT_ZOOM: str = "zoom 12 to 16"\n')
            self.assertEqual(web_evidence.product_zooms(tmp), (12, 14, 16), "an annotated assignment counts too")


class InputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-evidence-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def run_evidence(self, project: str, **kwargs):
        lines = []
        code = web_evidence.run(project, log=lines.append, **kwargs)
        return code, lines

    def test_without_chromium_not_checked(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        with mock.patch.object(qgis_run, "tool", return_value=None) as tool:
            code, lines = self.run_evidence(project)
        tool.assert_called_with("chromium")
        self.assertEqual((code, lines), (0, ["not checked: chromium missing"]))
        self.assertFalse(os.path.exists(os.path.join(project, "evidence")), "nothing is written")

    def test_missing_tiles_libraries_and_style_name_their_make_target(self):
        project = fake_project(os.path.join(self.tmp, "web"), tiles=False, vendor=False, style=False)
        with mock.patch.object(qgis_run, "tool", return_value="/usr/bin/chromium"):
            code, lines = self.run_evidence(project)
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["error: vendor/maplibre-gl.js, vendor/pmtiles.js missing: run make vendor",
                                 "error: design/build/maplibre-style.json missing: run make style",
                                 "error: tiles/*.pmtiles missing: run make tiles"])

    def test_a_product_without_a_zoom_range_needs_the_zooms_given(self):
        project = fake_project(os.path.join(self.tmp, "web"), zoom="1:25000")
        with mock.patch.object(qgis_run, "tool", return_value=None):
            code, lines = self.run_evidence(project)
            self.assertEqual(code, 1)
            self.assertEqual(lines, ["error: no zoom range in PRODUCT_ZOOM of build_tiles.py ('1:25000'): give the zooms with --zoom"])
            self.assertEqual(self.run_evidence(project, zooms=(13,)), (0, ["not checked: chromium missing"]))
            write(os.path.join(project, "build_tiles.py"), '"""The tiles, without a product zoom."""\n')
            self.assertEqual(self.run_evidence(project), (1, ["error: no PRODUCT_ZOOM in build_tiles.py: give the zooms with --zoom"]))
            write(os.path.join(project, "build_tiles.py"), 'LOW = 12\nPRODUCT_ZOOM = f"zoom {LOW} to 16"\n')
            self.assertEqual(self.run_evidence(project), (1, ['error: PRODUCT_ZOOM in build_tiles.py is no plain string like '
                                                              '"zoom 12 to 16": give the zooms with --zoom']))

    def test_a_folder_that_is_no_web_project_is_named(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        os.remove(os.path.join(project, "serve.py"))
        code, lines = self.run_evidence(project)
        self.assertEqual((code, lines), (1, [f"error: serve.py missing: {project} is no web map of kanevas (scaffold.py --template web-map)"]))

    def test_a_viewer_without_hash_true_is_refused_before_it_gives_three_equal_pictures(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        path = os.path.join(project, "index.html")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        write(path, text.replace(", hash: true", ""))                   # the viewer of kanevas 0.10
        with mock.patch.object(qgis_run, "tool", return_value="/usr/bin/chromium"):
            code, lines = self.run_evidence(project)
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["error: index.html has no hash: true in its map options, so it ignores the view in the address and "
                                 "every zoom would show the same picture: add hash: true to the options of new maplibregl.Map, "
                                 "or copy index.html from kanevas's templates/web-map"])

    def test_a_folder_with_brackets_finds_its_tiles(self):
        project = fake_project(os.path.join(self.tmp, "web [1]"))
        with mock.patch.object(qgis_run, "tool", return_value=None):
            self.assertEqual(self.run_evidence(project), (0, ["not checked: chromium missing"]))

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_a_crs_gdal_does_not_know_is_one_error_line(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        path = os.path.join(project, "data-sources.yaml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        write(path, text.replace("  crs: EPSG:25833\n  extent:", "  crs: EPSG:999999\n  extent:", 1))
        with mock.patch.object(qgis_run, "tool", return_value="/usr/bin/chromium"):
            code, lines = self.run_evidence(project)
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("error: project.crs 'EPSG:999999' of data-sources.yaml is no CRS GDAL knows: "), lines)
        self.assertFalse(os.path.exists(os.path.join(project, "evidence")))

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_a_chromium_that_cannot_be_started_is_not_checked_and_cleans_up(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        temp = os.path.join(self.tmp, "temp")
        os.makedirs(temp)
        threads = threading.active_count()
        with mock.patch.object(qgis_run, "tool", return_value=os.path.join(self.tmp, "no-such-chromium")), \
                mock.patch.object(tempfile, "tempdir", temp):
            code, lines = self.run_evidence(project)
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("not checked: chromium missing (cannot start "), lines)
        self.assertEqual(os.listdir(temp), [], "the throwaway profile is removed")
        self.assertEqual(threading.active_count(), threads, "the server thread has ended")

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_a_serve_py_that_cannot_serve_is_one_error_line(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        write(os.path.join(project, "serve.py"), 'raise RuntimeError("broken by hand")\n')
        with mock.patch.object(qgis_run, "tool", return_value="/usr/bin/chromium"):
            code, lines = self.run_evidence(project)
        self.assertEqual((code, lines), (1, ["error: serve.py cannot serve the project: RuntimeError: broken by hand"]))

    def test_a_profile_that_cannot_be_removed_is_named(self):
        lines = []
        with mock.patch.object(shutil, "rmtree"):                      # a helper still holds the folder (Windows)
            web_evidence.remove_profile(self.tmp, lines.append)
        self.assertEqual(lines, [f"not removed: the Chromium profile {self.tmp} (a Chromium process may still use it): remove it by hand"])

    def test_a_project_without_an_extent_is_refused(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        path = os.path.join(project, "data-sources.yaml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for extent in ("", "  extent: [400000, 5800000]\n"):
            with self.subTest(extent=extent):
                write(path, text.replace("  extent: [400000, 5800000, 406000, 5804000]\n", extent))
                with mock.patch.object(qgis_run, "tool", return_value="/usr/bin/chromium"):
                    code, lines = self.run_evidence(project)
                self.assertEqual((code, lines), (1, ["error: no project.extent in data-sources.yaml: the pictures are centred on it"]))

    def test_an_unreadable_data_sources_yaml_exits_2(self):
        project = fake_project(os.path.join(self.tmp, "web"))
        write(os.path.join(project, "data-sources.yaml"), "- just\n- a list\n")
        code, lines = self.run_evidence(project)
        self.assertEqual(code, 2)
        self.assertTrue(lines[0].startswith("cannot read data-sources.yaml: "), lines)

    def test_the_chromium_command_has_the_flags_a_throwaway_profile_and_the_view_in_the_hash(self):
        command = web_evidence.chromium_command("/usr/bin/chromium", "http://127.0.0.1:8123/#14/52.359689/13.575565",
                                                "/p/evidence/z14.png", "/tmp/kanevas-chromium-x")
        self.assertEqual(command, ["/usr/bin/chromium", "--headless=new", "--disable-gpu", "--use-angle=swiftshader",
                                   "--enable-unsafe-swiftshader", "--hide-scrollbars", "--window-size=1200,800",
                                   "--virtual-time-budget=15000", "--run-all-compositor-stages-before-draw",
                                   "--screenshot=/p/evidence/z14.png", "--user-data-dir=/tmp/kanevas-chromium-x",
                                   "http://127.0.0.1:8123/#14/52.359689/13.575565"])
        self.assertEqual(web_evidence.view_url(8123, 14, 52.3596894, 13.5755654), "http://127.0.0.1:8123/#14/52.359689/13.575565")

    def test_chromium_gets_a_home_inside_its_throwaway_profile(self):
        env = web_evidence.chromium_env("/tmp/kanevas-chromium-x", {"HOME": "/home/someone", "PATH": "/usr/bin",
                                                                    "XDG_CONFIG_HOME": "/home/someone/.config"}, "linux")
        self.assertEqual(env["HOME"], os.path.join("/tmp/kanevas-chromium-x", "home"))
        for name in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
            self.assertTrue(env[name].startswith("/tmp/kanevas-chromium-x" + os.sep), env[name])
        self.assertEqual(env["PATH"], "/usr/bin")
        windows = {"USERPROFILE": "C:\\Users\\someone", "PATH": "C:\\Windows"}
        self.assertEqual(web_evidence.chromium_env("C:\\Temp\\kanevas-chromium-x", windows, "win32"), windows, "nothing extra on Windows")

    def test_the_viewer_takes_the_view_from_the_address(self):
        with open(os.path.join(TEMPLATE, "index.html"), encoding="utf-8") as f:
            self.assertIn("hash: true", f.read())


@needs_qgis
class LooksDrawnTest(unittest.TestCase):
    def test_looks_drawn_rejects_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [blank_png(os.path.join(tmp, "blank.png")), two_colour_png(os.path.join(tmp, "noise.png")),
                     drawn_png(os.path.join(tmp, "drawn.png")), os.path.join(tmp, "missing.png")]
            self.assertLess(os.path.getsize(paths[0]), web_evidence.MIN_BYTES)
            self.assertGreater(os.path.getsize(paths[1]), web_evidence.MIN_BYTES, "the noise fails on its colours, not on its size")
            code, out, err = run_qgis("import sys, web_evidence\nfor path in sys.argv[1:]: print(web_evidence.looks_drawn(path))", *paths)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.split(), ["False", "False", "True", "False"])


@needs_qgis
@posix_only
class FakeChromiumTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-evidence-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.project = fake_project(os.path.join(self.tmp, "web"))
        self.log = os.path.join(self.tmp, "chromium.log")
        self.profiles = os.path.join(self.tmp, "temp")
        os.makedirs(self.profiles)
        self.env = {**os.environ, "PATH": fake_chromium(os.path.join(self.tmp, "bin")) + os.pathsep + os.environ["PATH"],
                    "TMPDIR": self.profiles, "FAKE_LOG": self.log, "FAKE_BLANK_ZOOM": "16",
                    "FAKE_DRAWN": drawn_png(os.path.join(self.tmp, "drawn.png")),
                    "FAKE_BLANK": blank_png(os.path.join(self.tmp, "blank.png"))}

    def evidence(self, timeout: float = 60, **env):
        code, out, err = run_qgis(RUN, self.project, str(timeout), env={**self.env, **env})
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        return int(lines[-1].split()[1]), lines[:-1]

    def left_profiles(self) -> list:
        """The profile folders of Chromium left in the temp folder (QGIS leaves its own qt_temp-* there)."""
        return [name for name in os.listdir(self.profiles) if name.startswith("kanevas-chromium-")]

    def logged(self) -> list:
        with open(self.log, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_three_zooms_each_a_picture_and_a_report_and_a_blank_one_fails(self):
        code, lines = self.evidence()
        self.assertEqual(code, 1, lines)
        self.assertRegex(lines[0], r"^z12: evidence/z12\.png drawn \(\d+ bytes, \d+ colours\)$")
        self.assertRegex(lines[1], r"^z14: evidence/z14\.png drawn ")
        self.assertRegex(lines[2], r"^z16: evidence/z16\.png looks blank \(\d+ bytes, 1 colour; a drawn map has more than 20000 bytes and 8 colours\)$")
        self.assertEqual(lines[3], "wrote evidence/evidence.md: 2 of 3 drawn")
        self.assertEqual(sorted(os.listdir(os.path.join(self.project, "evidence"))), ["evidence.md", "z12.png", "z14.png", "z16.png"])
        with open(os.path.join(self.project, "evidence", "evidence.md"), encoding="utf-8") as f:
            report = f.read()
        self.assertTrue(report.startswith("# Evidence of the web map Mini\n"), report)
        self.assertIn("| 12 | ![zoom 12](z12.png) | drawn (", report)
        self.assertIn("| 16 | ![zoom 16](z16.png) | looks blank (", report)
        calls = [line for line in self.logged() if line.startswith("--headless")]
        self.assertEqual([call.split()[-1].split("#")[1] for call in calls],
                         ["12/52.359689/13.575565", "14/52.359689/13.575565", "16/52.359689/13.575565"])
        self.assertTrue(all(call.split()[-1].startswith("http://127.0.0.1:") for call in calls))
        profiles = [line.split(": ", 1)[1] for line in self.logged() if line.startswith("profile there: ")]
        self.assertEqual(len(profiles), 3, "chromium was given a profile folder that exists")
        self.assertTrue(all(os.path.dirname(profile) == self.profiles for profile in profiles), profiles)
        homes = [line.split(": ", 1)[1] for line in self.logged() if line.startswith("home: ")]
        self.assertEqual(len(homes), 3)                       # Chromium opens ~/.pki/nssdb whatever --user-data-dir says
        self.assertTrue(all(home.startswith(profile + os.sep) for home, profile in zip(homes, profiles)), (homes, profiles))
        self.assertEqual(self.left_profiles(), [], "the throwaway profile is removed")

    def test_all_drawn_exits_0_and_an_old_picture_never_counts(self):
        write(os.path.join(self.project, "evidence", "z14.png"), b"old", "wb")
        code, lines = self.evidence(FAKE_BLANK_ZOOM="none")
        self.assertEqual((code, lines[-1]), (0, "wrote evidence/evidence.md: 3 of 3 drawn"))
        self.assertGreater(os.path.getsize(os.path.join(self.project, "evidence", "z14.png")), web_evidence.MIN_BYTES)

    def test_a_chromium_that_hangs_is_stopped_and_named(self):
        code, lines = self.evidence(timeout=2, FAKE_SLEEP="30")
        self.assertEqual((code, lines), (1, ["error: z12: chromium gave no picture within 2 s"]))
        pid = int(next(line for line in self.logged() if line.startswith("pid ")).split()[1])
        with self.assertRaises(ProcessLookupError, msg="the hanging chromium is killed"):
            os.kill(pid, 0)
        self.assertEqual(self.left_profiles(), [], "the throwaway profile is removed")


@unittest.skipUnless(E2E, "end to end: run make e2e (or set KANEVAS_E2E=1)")
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO and qgis_run.pmtiles_driver(), "no osgeo with the PMTiles driver")
@unittest.skipUnless(shutil.which("make"), "make not installed")
@unittest.skipUnless(qgis_run.tool("chromium"), "chromium not installed")
class EvidenceEndToEndTest(unittest.TestCase):
    """The mini web project built the way a user builds it, then `make evidence` with the real Chromium."""

    @classmethod
    def setUpClass(cls):
        import test_web_map
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-evidence-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.out = os.path.join(cls.tmp, "project")
        os.makedirs(os.path.join(cls.out, "design"))
        shutil.copy(test_scaffold.TOKENS, os.path.join(cls.out, "design", "tokens.json"))
        shutil.copytree(os.path.join(test_scaffold.MINI, "symbols"), os.path.join(cls.out, "design", "symbols"))
        test_web_map.scaffold_web(cls.out, tokens=os.path.join(cls.out, "design", "tokens.json"))
        shutil.copy(os.path.join(test_scaffold.MINI, "data-sources.yaml"), os.path.join(cls.out, "data-sources.yaml"))
        make_fixture.make(cls.out)
        try:
            socket.create_connection((VENDOR_HOST, 443), timeout=10).close()
        except OSError as error:
            raise unittest.SkipTest(f"no network: cannot reach {VENDOR_HOST} for make vendor ({error})")
        cls.vendor = subprocess.run(["make", "vendor"], cwd=cls.out, capture_output=True)
        if cls.vendor.returncode != 0:
            said = test_scaffold.text(cls.vendor)
            if any(sign in said for sign in OFFLINE):                 # the net went away after the probe
                raise unittest.SkipTest("no network: make vendor " + (said.strip().splitlines() or ["failed"])[-1])
            return                                                    # a wrong sum or any other failure: the test fails on it
        for target in ("style", "tiles", "glyphs"):         # glyphs may be missing here: the labels are then off, the map draws
            subprocess.run(["make", target], cwd=cls.out, capture_output=True)
        cls.temp = os.path.join(cls.tmp, "temp")
        os.makedirs(cls.temp)
        cls.result = subprocess.run(["make", "evidence"], cwd=cls.out, capture_output=True, env={**os.environ, "TMPDIR": cls.temp})

    def test_evidence_three_zooms(self):
        self.assertEqual(self.vendor.returncode, 0, "make vendor failed: " + test_scaffold.text(self.vendor))
        output = test_scaffold.text(self.result)
        self.assertEqual(self.result.returncode, 0, output)
        for zoom in (12, 14, 16):
            self.assertRegex(output, rf"\nz{zoom}: evidence/z{zoom}\.png drawn \(\d+ bytes, \d+ colours\)\n")
        self.assertIn("wrote evidence/evidence.md: 3 of 3 drawn", output)
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "evidence"))), ["evidence.md", "z12.png", "z14.png", "z16.png"])
        self.assertFalse([name for name in os.listdir(self.temp) if name.startswith("kanevas-chromium-")], "the profile is removed")


if __name__ == "__main__":
    unittest.main()
