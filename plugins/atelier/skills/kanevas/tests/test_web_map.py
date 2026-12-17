"""The template web-map: the range server, the viewer, the vendor script, the tiles and the glyphs.

Run: python3 -m unittest tests.test_web_map -v   (from the skill folder)

The server tests start serve.py's server on 127.0.0.1 with a free port, in a thread, over files in /tmp. The tile test needs osgeo
with GDAL's PMTiles driver, the glyph tests need a glyph builder (`build_pbf_glyphs`) and the DejaVu Sans fonts; a test that lacks
one skips itself. The fetch script is tried against a local mirror that serves wrong files: no JavaScript is downloaded. Everything
is written to /tmp and removed at the end; no JavaScript library is in the repository.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertEqual(a, b)` is `assert_equal b, a`;
`with self.subTest(x=x):` reports each x on its own; `mock.patch.object(obj, "name")` stubs a method for a block;
`threading.Thread(target=f)` runs f beside the test; `importlib` loads a Python file by path, like `load "path.rb"`.
"""
import http.client
import importlib.util
import inspect
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path[:0] = [SCRIPTS, HERE]
import datasources  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import scaffold  # noqa: E402
import tokens_io  # noqa: E402
import web_style  # noqa: E402
from tokens_io import ext  # noqa: E402

TEMPLATE = os.path.join(SKILL, "templates", "web-map")
MINI = os.path.join(HERE, "fixtures", "mini")
TOKENS = os.path.join(MINI, "tokens.json")
NAME = "mini-web"
HAS_PMTILES = qgis_run.pmtiles_driver()
needs_pmtiles = unittest.skipUnless(HAS_PMTILES and make_fixture.OSGEO, "no osgeo with the PMTiles driver")
needs_glyph_tool = unittest.skipUnless(qgis_run.tool("build_pbf_glyphs"), "build_pbf_glyphs not installed")
posix_only = unittest.skipUnless(os.name == "posix", "the fake tools are shell scripts")


def load_file(path: str, name: str):
    """A Python file loaded by its path (the template files are not on sys.path)."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


serve = load_file(os.path.join(TEMPLATE, "serve.py"), "kanevas_web_map_serve")


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path: str, content, mode: str = "w") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8", "newline": "\n"})) as f:
        f.write(content)


def fake_tool(folder: str, name: str, script: str) -> str:
    path = os.path.join(folder, name)
    write(path, "#!/bin/sh\n" + script)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


def scaffold_web(out: str, product: str = "Web", name: str = NAME, tokens: str = TOKENS) -> list:
    return scaffold.scaffold("web-map", tokens, out, product, name)


def run(*argv: str, cwd: str = None, env: dict = None):
    return subprocess.run([sys.executable, *argv], capture_output=True, cwd=cwd, env={"PROJ_DEBUG": "0", **os.environ, **(env or {})})


def first_line(process, timeout: float = 30) -> bytes:
    """The first line `process` writes to its stdout pipe, or b"" when none comes within `timeout` seconds: a server that fails to
    start makes the test fail on its line instead of hanging in readline. The caller ends the process, which ends the reader."""
    got = []
    reader = threading.Thread(target=lambda: got.append(process.stdout.readline()), daemon=True)
    reader.start()
    reader.join(timeout)
    return got[0] if got else b""


def text(result) -> str:
    return result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")


# ---------------------------------------------------------------- the server

class ServerTest(unittest.TestCase):
    DATA = bytes(range(256)) * 4                       # 1024 bytes, every byte its own index mod 256

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-serve-")
        cls.root = os.path.join(cls.tmp, "web")
        write(os.path.join(cls.root, "data.bin"), cls.DATA, "wb")
        write(os.path.join(cls.root, "tiles", "mini.pmtiles"), cls.DATA, "wb")
        write(os.path.join(cls.root, "glyphs", "Font Regular", "0-255.pbf"), b"\x0a\x01x", "wb")
        write(os.path.join(cls.root, "style.json"), "{}\n")
        write(os.path.join(cls.root, "app.js"), "1\n")
        write(os.path.join(cls.root, "app.mjs"), "1\n")
        write(os.path.join(cls.root, "empty.txt"), "")
        write(os.path.join(cls.root, "index.html"), "<p>root</p>\n")
        write(os.path.join(cls.root, "sub", "index.html"), "<p>sub</p>\n")
        write(os.path.join(cls.tmp, "secret.txt"), "SECRET\n")
        write(os.path.join(cls.tmp, "outside", "secret2.txt"), "SECRET\n")
        cls.symlinks = os.name == "posix"
        if cls.symlinks:
            os.symlink(os.path.join(cls.tmp, "secret.txt"), os.path.join(cls.root, "link-file"))
            os.symlink(os.path.join(cls.tmp, "outside"), os.path.join(cls.root, "link-dir"))
            os.symlink(os.path.join(cls.root, "data.bin"), os.path.join(cls.root, "link-in"))
        cls.httpd = serve.make_server(0, cls.root)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def get(self, path: str, headers: dict = None, method: str = "GET"):
        """(status, headers, body) of a request; the path goes on the wire as written (no normalising)."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.putrequest(method, path, skip_accept_encoding=True, skip_host="Host" in (headers or {}))
            for key, value in (headers or {}).items():
                connection.putheader(key, value)
            connection.endheaders()
            response = connection.getresponse()
            return response.status, {key.lower(): value for key, value in response.getheaders()}, response.read()
        finally:
            connection.close()

    def test_range_206_and_content_range(self):
        for asked, content_range, expected in (("bytes=0-9", "bytes 0-9/1024", self.DATA[0:10]),
                                               ("bytes=1000-", "bytes 1000-1023/1024", self.DATA[1000:]),
                                               ("bytes=-10", "bytes 1014-1023/1024", self.DATA[-10:]),
                                               ("bytes=500-5000", "bytes 500-1023/1024", self.DATA[500:]),
                                               ("bytes=1023-1023", "bytes 1023-1023/1024", self.DATA[-1:])):
            with self.subTest(asked=asked):
                status, headers, body = self.get("/tiles/mini.pmtiles", {"Range": asked})
                self.assertEqual(status, 206)
                self.assertEqual(headers["content-range"], content_range)
                self.assertEqual(headers["content-length"], str(len(expected)))
                self.assertEqual(headers["accept-ranges"], "bytes")
                self.assertEqual(body, expected)

    def test_a_head_request_with_a_range_has_the_headers_and_no_body(self):
        status, headers, body = self.get("/data.bin", {"Range": "bytes=0-9"}, method="HEAD")
        self.assertEqual((status, headers["content-range"], headers["content-length"], body), (206, "bytes 0-9/1024", "10", b""))

    def test_no_range_is_the_whole_file_and_says_it_takes_ranges(self):
        status, headers, body = self.get("/data.bin")
        self.assertEqual((status, body, headers["accept-ranges"]), (200, self.DATA, "bytes"))
        self.assertNotIn("content-range", headers)

    def test_several_ranges_or_garbage_give_the_whole_file(self):
        for asked in ("bytes=0-1,5-6", "items=0-4", "bytes=5-2", "bytes=", "bytes=x-y", "0-4",
                      "bytes=" + "9" * 5000 + "-", "bytes=-" + "9" * 5000, "bytes=0-" + "9" * 5000):
            with self.subTest(asked=asked):
                status, headers, body = self.get("/data.bin", {"Range": asked})
                self.assertEqual((status, body), (200, self.DATA))
                self.assertEqual(headers["accept-ranges"], "bytes")

    def test_a_foreign_host_is_refused_and_this_machine_is_served(self):        # DNS rebinding: a page of another name reaches 127.0.0.1
        for host in ("attacker.example", f"attacker.example:{self.port}", "127.0.0.1", f"127.0.0.1.attacker.example:{self.port}",
                     f"localhost.attacker.example:{self.port}", "[::1]:1", ""):
            with self.subTest(host=host):
                for path in ("/data.bin", "/index.html", "/"):
                    status, _, body = self.get(path, {"Host": host})
                    self.assertEqual(status, 421, f"{path} with Host {host!r}")
                    self.assertNotIn(self.DATA[:8], body)
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"LocalHost:{self.port}"):
            with self.subTest(host=host):
                self.assertEqual(self.get("/data.bin", {"Host": host})[0], 200)

    def test_a_head_request_with_a_foreign_host_is_refused_too(self):
        self.assertEqual(self.get("/data.bin", {"Host": "attacker.example"}, method="HEAD")[0], 421)

    def test_a_name_that_starts_with_a_dot_is_not_served(self):
        write(os.path.join(self.root, ".git", "config"), "[core]\n")
        write(os.path.join(self.root, ".hidden.txt"), "SECRET\n")
        write(os.path.join(self.root, "sub", ".claude", "settings.json"), "{}\n")
        write(os.path.join(self.root, "sub", ".env"), "KEY=1\n")
        for path in ("/.git/config", "/.git/", "/.git", "/.hidden.txt", "/sub/.claude/settings.json", "/sub/.env", "/%2egit/config",
                     "/%2Ehidden.txt", "/sub/%2eclaude/settings.json", "/./.git/config", "/sub/../.git/config", "//.git/config"):
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], 404)
        self.assertEqual(self.get("/sub/")[0], 200)                                # a normal folder next to a dot folder still works
        self.assertEqual(self.get("/./data.bin")[0], 200)                          # a single dot is the folder itself, not a dot name

    def test_range_416(self):
        for asked in ("bytes=1024-", "bytes=5000-6000", "bytes=-0"):
            with self.subTest(asked=asked):
                status, headers, body = self.get("/data.bin", {"Range": asked})
                self.assertEqual(status, 416)
                self.assertEqual(headers["content-range"], "bytes */1024")
                self.assertEqual(body, b"")
        status, headers, _ = self.get("/empty.txt", {"Range": "bytes=0-"})
        self.assertEqual((status, headers["content-range"]), (416, "bytes */0"), "no byte of an empty file can be asked for")
        self.assertEqual(self.get("/empty.txt")[0:3:2], (200, b""))

    def test_no_escape_from_root(self):
        secret = os.path.join(self.tmp, "secret.txt")
        paths = ["/../secret.txt", "/%2e%2e/secret.txt", "/%2E%2E%2Fsecret.txt", "/..%2fsecret.txt", "/a/../../secret.txt",
                 "/sub/../../secret.txt", "/%2e%2e", "/..", "/..%5csecret.txt", "/..\\secret.txt", "/etc/passwd", "//etc/passwd",
                 "/%2fetc%2fpasswd", "/C:/Windows/win.ini", "/%00", "/data.bin%00.txt", "/" + secret, "//" + secret,
                 "/%2e%2e/%2e%2e/" + secret.lstrip("/"), "/./../secret.txt"]
        if self.symlinks:                                           # a symlink that leaves the folder is no way out
            paths += ["/link-file", "/link-dir/secret2.txt", "/link-dir/", "/link-dir"]
        for path in paths:
            with self.subTest(path=path):
                status, _, body = self.get(path)
                self.assertEqual(status, 404, path)
                self.assertNotIn(b"SECRET", body)
        if self.symlinks:
            self.assertEqual(self.get("/link-in", {"Range": "bytes=0-3"})[0], 206, "a symlink inside the folder is fine")

    def test_the_server_binds_127_0_0_1_only_and_cannot_be_told_otherwise(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")
        self.assertEqual(serve.HOST, "127.0.0.1")
        self.assertEqual(list(inspect.signature(serve.make_server).parameters), ["port", "root", "quiet"], "no parameter for a host")

    def test_mime_types(self):
        for path, mime in (("/glyphs/Font%20Regular/0-255.pbf", "application/x-protobuf"), ("/tiles/mini.pmtiles", "application/octet-stream"),
                           ("/style.json", "application/json"), ("/app.js", "text/javascript"), ("/app.mjs", "text/javascript"),
                           ("/index.html", "text/html; charset=utf-8")):
            with self.subTest(path=path):
                status, headers, _ = self.get(path)
                self.assertEqual((status, headers["content-type"]), (200, mime))

    def test_a_folder_gives_its_index_html_and_never_a_listing(self):
        self.assertEqual(self.get("/")[0:3:2], (200, b"<p>root</p>\n"))
        self.assertEqual(self.get("/sub/")[0:3:2], (200, b"<p>sub</p>\n"))
        status, headers, _ = self.get("/sub")
        self.assertEqual((status, headers["location"]), (301, "/sub/"))
        status, headers, _ = self.get("//sub")
        self.assertEqual((status, headers["location"]), (301, "/sub/"), "never a redirect to another host: //sub/ would be one")
        self.assertEqual(self.get("/tiles/")[0], 404)
        self.assertEqual(self.get("/nothing.txt")[0], 404)

    def test_first_line_gives_up_on_a_process_that_says_nothing(self):          # final review flaky 4: fail, never hang
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdout=subprocess.PIPE)
        try:
            self.assertEqual(first_line(process, timeout=0.5), b"")
        finally:
            process.kill()
            process.communicate(timeout=10)

    def test_the_serve_command_says_where_it_listens(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(TEMPLATE, "serve.py"), tmp)
            process = subprocess.Popen([sys.executable, os.path.join(tmp, "serve.py"), "0"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                line = first_line(process).decode("utf-8")
            finally:
                process.terminate()
                process.communicate(timeout=10)
            self.assertRegex(line, r"^serving .+ at http://127\.0\.0\.1:\d+/ \(Ctrl-C stops it\)$")
            bad = subprocess.run([sys.executable, os.path.join(tmp, "serve.py"), "http"], capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"usage: serve.py [port]", bad.stdout)


# ---------------------------------------------------------------- the files of the template

class TemplateFilesTest(unittest.TestCase):
    def test_index_has_no_remote_url(self):
        html = read(os.path.join(TEMPLATE, "index.html"))
        self.assertIsNone(re.search(r"https?://|(?:src|href)\s*=\s*[\"']?//", html, re.I), "no address outside this folder")
        for local in ("vendor/maplibre-gl.js", "vendor/pmtiles.js", "vendor/maplibre-gl.css", "design/build/maplibre-style.json"):
            self.assertIn(local, html)

    def test_index_registers_the_pmtiles_protocol_and_makes_the_style_paths_absolute(self):
        html = read(os.path.join(TEMPLATE, "index.html"))
        for part in ('addProtocol("pmtiles", protocol.tile)', "new pmtiles.Protocol()", "style.glyphs = root + style.glyphs",
                     'at("design/build/" + style.sprite)', "customAttribution"):
            self.assertIn(part, html)

    def test_vendor_readme_names_versions_and_licence(self):
        readme = read(os.path.join(TEMPLATE, "vendor", "README.md"))
        fetch = read(os.path.join(TEMPLATE, "vendor", "fetch.sh"))
        for variable in ("MAPLIBRE_VERSION", "PMTILES_VERSION"):
            version = re.search(rf"^{variable}=(\d+\.\d+\.\d+)$", fetch, re.M).group(1)
            self.assertIn(version, readme, variable)
        self.assertIn("BSD-3-Clause", readme)
        for licence in ("LICENSE-maplibre-gl.txt", "LICENSE-pmtiles.txt"):         # final review minor 7: both licences come along
            self.assertIn(licence, readme)
            self.assertIn(licence, fetch)

    def test_the_template_has_no_javascript_and_vendor_has_two_files(self):
        found = [os.path.relpath(os.path.join(here, name), TEMPLATE).replace(os.sep, "/")
                 for here, _, names in os.walk(TEMPLATE) for name in names if not name.endswith(".pyc")]
        self.assertEqual([path for path in found if path.endswith((".js", ".mjs", ".css", ".map")) or "LICENSE" in path], [])
        self.assertEqual(sorted(path for path in found if path.startswith("vendor/")), ["vendor/README.md", "vendor/fetch.sh"])

    def test_fetch_sh_pins_the_files_with_a_sum_and_has_a_valid_syntax(self):
        fetch = read(os.path.join(TEMPLATE, "vendor", "fetch.sh"))
        self.assertIn("curl -f", fetch)
        self.assertEqual(len(re.findall(r"\b[0-9a-f]{64}\b", fetch)), 5, "a SHA-256 for each of the five files")
        for shell in ("bash", "zsh"):
            if shutil.which(shell):
                self.assertEqual(subprocess.run([shell, "-n", os.path.join(TEMPLATE, "vendor", "fetch.sh")], capture_output=True).returncode, 0, shell)

    @unittest.skipUnless(shutil.which("curl"), "curl not installed")
    def test_fetch_sh_throws_a_file_with_a_wrong_sum_away_in_bash_and_in_zsh(self):
        with tempfile.TemporaryDirectory() as tmp:
            mirror = os.path.join(tmp, "mirror")
            for rel in ("maplibre-gl@5.24.2/dist/maplibre-gl.js", "maplibre-gl@5.24.2/dist/maplibre-gl.css",
                        "maplibre-gl@5.24.2/LICENSE.txt", "pmtiles@4.5.0/dist/pmtiles.js",
                        "gh/protomaps/PMTiles@2a924423ca7db9a17157e5b17cb50437ac2c5f62/LICENSE"):
                write(os.path.join(mirror, *rel.split("/")), "not the library\n")
            httpd = serve.make_server(0, mirror)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                for shell in [name for name in ("bash", "zsh") if shutil.which(name)]:
                    with self.subTest(shell=shell):
                        vendor = os.path.join(tmp, shell, "vendor")
                        os.makedirs(vendor)
                        shutil.copy(os.path.join(TEMPLATE, "vendor", "fetch.sh"), vendor)
                        mirrors = {"VENDOR_CDN": f"http://127.0.0.1:{httpd.server_address[1]}",
                                   "VENDOR_GH_CDN": f"http://127.0.0.1:{httpd.server_address[1]}/gh"}
                        result = subprocess.run([shell, os.path.join(vendor, "fetch.sh")], capture_output=True, env={**os.environ, **mirrors})
                        self.assertEqual(result.returncode, 1, text(result))
                        self.assertEqual(sorted(os.listdir(vendor)), ["fetch.sh"], "nothing unchecked stays")
                        self.assertIn(b"FAILED   maplibre-gl.js: SHA-256 is ", result.stderr)
                        self.assertIn(b"FAILED   LICENSE-pmtiles.txt: SHA-256 is ", result.stderr)
                        missing = subprocess.run([shell, os.path.join(vendor, "fetch.sh")], capture_output=True,
                                                 env={**os.environ, "VENDOR_CDN": f"http://127.0.0.1:{httpd.server_address[1]}/none"})
                        self.assertEqual(missing.returncode, 1)
                        self.assertIn(b"cannot download", missing.stderr)
            finally:
                httpd.shutdown()
                httpd.server_close()


# ---------------------------------------------------------------- the scaffold

class ScaffoldWebMapTest(unittest.TestCase):
    FILES = {"build_tiles.py", "build_glyphs.py", "serve.py", "index.html", "vendor/README.md", "vendor/fetch.sh", "README.md",
             "Makefile", "data-sources.yaml", ".claude/rules/map-style.md", "models/prepare_layer.model3"}

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-webmap-")
        self.out = os.path.join(self.tmp, "project")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_template_is_listed_and_writes_its_files_with_the_slots_filled(self):
        self.assertIn("web-map", scaffold.templates())
        written = scaffold_web(self.out)
        self.assertEqual({os.path.relpath(path, self.out).replace(os.sep, "/") for path in written}, self.FILES)
        for path in written:
            self.assertNotIn("{{", read(path), path)
        for python in ("build_tiles.py", "build_glyphs.py", "serve.py"):
            compile(read(os.path.join(self.out, python)), python, "exec")
        tiles = read(os.path.join(self.out, "build_tiles.py"))
        self.assertIn('PRODUCT_ZOOM = "zoom 12 to 16"', tiles)
        self.assertIn(json.dumps(SCRIPTS), tiles)
        self.assertIn(f'TOKENS  := "{os.path.relpath(TOKENS, self.out).replace(os.sep, "/")}"', read(os.path.join(self.out, "Makefile")))
        readme = read(os.path.join(self.out, "README.md"))
        for value in ("Web", "full-width page", "zoom 12 to 16", "EPSG:25833", NAME):
            self.assertIn(value, readme)

    def test_the_shell_script_stays_executable(self):
        scaffold_web(self.out)
        if os.name == "posix":
            for name in ("vendor/fetch.sh", "build_tiles.py", "serve.py"):
                self.assertTrue(os.access(os.path.join(self.out, name), os.X_OK), name)

    def test_data_sources_keep_a_scale_for_the_qgis_styles_and_say_why(self):
        scaffold_web(self.out)
        sources = read(os.path.join(self.out, "data-sources.yaml"))
        self.assertIn('name: "Web"', sources)
        self.assertIn('scale: "1:25000"', sources)
        self.assertIn("a web map has zoom levels", sources)
        self.assertNotIn("zoom 12", sources.split("layers:")[0].replace("a web map has zoom levels", ""), "the zoom is in build_tiles.py")

    def test_scaffold_never_overwrites_hand_work(self):                # Review Focus 4
        scaffold_web(self.out)
        mine = os.path.join(self.out, f"meine-{NAME}.qgz")
        write(mine, "hand work\n")
        for rel in ("index.html", "vendor/fetch.sh"):
            write(os.path.join(self.out, rel), "changed by hand\n")
        before = {rel: read(os.path.join(self.out, rel)) for rel in ("index.html", "vendor/fetch.sh", f"meine-{NAME}.qgz")}
        again = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", TOKENS, "--product", "Web", "--name", NAME,
                    "--out", self.out)
        self.assertEqual(again.returncode, 1, text(again))
        for name in self.FILES - {".claude/rules/map-style.md"}:
            self.assertIn(os.path.basename(name), text(again))
        self.assertEqual({rel: read(os.path.join(self.out, rel)) for rel in before}, before)

    def test_a_print_product_is_no_web_map_and_the_other_way_round(self):
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_web(self.out, product="Sheet")
        self.assertIn("web-map is for a screen product", "\n".join(raised.exception.lines))
        self.assertFalse(os.path.exists(self.out))
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold.scaffold("sheet-inset", TOKENS, self.out, "Web", NAME)
        self.assertIn("sheet-inset is for a print product", "\n".join(raised.exception.lines))

    def test_a_zoom_range_that_is_no_range_is_refused_before_anything_is_written(self):
        data = json.loads(read(TOKENS))
        data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"][1]["scale"] = "zoom 16 to 12"
        broken = os.path.join(self.tmp, "tokens.json")
        write(broken, json.dumps(data))
        result = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", broken, "--product", "Web", "--name", NAME,
                     "--out", self.out)
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn(f"product 'Web': scale 'zoom 16 to 12' is not {web_style.ZOOM_HINT}", text(result).splitlines()[0])
        self.assertFalse(os.path.exists(self.out))

    def test_the_cli_reports_what_it_wrote(self):
        result = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", TOKENS, "--product", "Web", "--name", NAME,
                     "--out", self.out)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn(b"wrote vendor/fetch.sh\n", result.stdout)
        self.assertIn(f'scaffolded web-map for "Web" into {self.out}: 11 files\n'.encode("utf-8"), result.stdout)

    def test_the_build_scripts_share_one_stop(self):                  # R12: the exception of a build is defined once
        scaffold_web(self.out)
        for script in ("build_tiles.py", "build_glyphs.py"):
            module = load_file(os.path.join(self.out, script), "kanevas_stop_" + script[:-3])
            self.assertIs(module.Stop, qgis_run.Stop, script)

    def test_the_readme_names_the_ofl_rule_the_labels_line_and_the_range_server(self):
        scaffold_web(self.out)
        readme = read(os.path.join(self.out, "README.md"))
        for part in ("OFL rule", "Reserved Font Name", "labels off: no glyph builder", "byte ranges", "make vendor",
                     "fetch npm packages", "`@maplibre/maplibre-gl-style-spec`", "say yes to the download"):     # final review I3
            self.assertIn(part, readme)


# ---------------------------------------------------------------- tiles

@needs_pmtiles
class BuildTilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-tiles-")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def project(self, name: str = "p") -> str:
        """A scaffolded web project with the mini project's data-sources.yaml and its GeoPackage."""
        out = os.path.join(self.tmp, name)
        shutil.rmtree(out, ignore_errors=True)
        scaffold_web(out)
        shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(out, "data-sources.yaml"))
        make_fixture.make(out)
        return out

    def build(self, project: str, *more: str, env: dict = None):
        """build_tiles.py with GDAL's PMTiles driver (the default `auto` takes tippecanoe where it is installed); `more` may name another engine."""
        engine = [] if "--engine" in more else ["--engine", "gdal"]
        return run(os.path.join(project, "build_tiles.py"), "--data-sources", "data-sources.yaml", "--out", "tiles", *engine, *more, cwd=project, env=env)

    @staticmethod
    def read_archive(path: str, zoom: int = 14) -> dict:
        """{layer: [field names]} of a PMTiles archive at one zoom, and the archive's metadata under the key None."""
        from osgeo import gdal
        gdal.UseExceptions()
        archive = gdal.OpenEx(path, gdal.OF_VECTOR, open_options=[f"ZOOM_LEVEL={zoom}"])
        found = {None: archive.GetMetadata()}
        for index in range(archive.GetLayerCount()):
            layer = archive.GetLayer(index)
            definition = layer.GetLayerDefn()
            found[layer.GetName()] = [definition.GetFieldDefn(i).GetName() for i in range(definition.GetFieldCount())]
        return found

    @staticmethod
    def sights_lon_lat(path: str) -> tuple:
        """(lon, lat) of the one feature of the layer `sights` in an archive, read at the highest zoom."""
        from osgeo import gdal, osr
        gdal.UseExceptions()
        archive = gdal.OpenEx(path, gdal.OF_VECTOR, open_options=["ZOOM_LEVEL=16"])
        feature = archive.GetLayerByName("sights").GetNextFeature()
        x, y = feature.GetGeometryRef().Centroid().GetPoint_2D()                                         # Web Mercator metres
        source, target = osr.SpatialReference(), osr.SpatialReference()
        source.ImportFromEPSG(3857)
        target.ImportFromEPSG(4326)
        for srs in (source, target):
            srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        lon, lat, _ = osr.CoordinateTransformation(source, target).TransformPoint(x, y)
        return lon, lat

    def assert_sights_in_place(self, path: str):
        """The fixture's sight lies at (402750, 5801650) in EPSG:25833: the tiles hold it at that lon/lat (swapped axes or a missed
        reprojection would put it far away)."""
        from osgeo import osr
        source, target = osr.SpatialReference(), osr.SpatialReference()
        source.ImportFromEPSG(25833)
        target.ImportFromEPSG(4326)
        for srs in (source, target):
            srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        lon, lat, _ = osr.CoordinateTransformation(source, target).TransformPoint(402750, 5801650)
        found = self.sights_lon_lat(path)
        self.assertAlmostEqual(found[0], lon, delta=0.001, msg=f"lon, lat {found} instead of {(lon, lat)}")
        self.assertAlmostEqual(found[1], lat, delta=0.001, msg=f"lon, lat {found} instead of {(lon, lat)}")

    def test_build_tiles_writes_pmtiles(self):
        project = self.project()
        result = self.build(project)
        self.assertEqual(result.returncode, 0, text(result))
        path = os.path.join(project, "tiles", "Mini.pmtiles")
        self.assertTrue(os.path.isfile(path))
        found = self.read_archive(path)
        meta = found.pop(None)
        self.assertEqual((meta["minzoom"], meta["maxzoom"], meta["name"]), ("12", "16", "Mini"), "the zoom range of the product")
        self.assertEqual(sorted(found), ["landcover", "places", "roads", "sights", "streets", "water"], "the source layers are the layer ids")
        self.assertEqual({layer: fields[1:] for layer, fields in found.items()},      # fields[0] is mvt_id
                         {"landcover": ["kind"], "water": ["name"], "roads": ["class"], "sights": ["name"], "places": ["name"],
                          "streets": ["name"]})
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertIn("landcover: 5 feature(s)", lines)
        self.assertIn("roads: 4 feature(s)", lines)
        self.assertTrue(lines[-1].startswith("→ tiles") and lines[-1].endswith("Mini.pmtiles: 6 layers, zoom 12 to 16 (gdal)"), lines[-1])
        self.assertEqual(sorted(os.listdir(os.path.join(project, "tiles"))), ["Mini.pmtiles"], "the staging files are gone")
        self.assert_sights_in_place(path)

    def test_only_the_contract_fields_are_kept(self):
        project = self.project()
        from osgeo import ogr
        source = ogr.Open(os.path.join(project, "mini.gpkg"), 1)
        source.GetLayerByName("landcover").CreateField(ogr.FieldDefn("extra", ogr.OFTString))     # an attribute the contract does not name
        source = None
        self.assertEqual(self.build(project).returncode, 0)
        self.assertEqual(self.read_archive(os.path.join(project, "tiles", "Mini.pmtiles"))["landcover"], ["mvt_id", "kind"])

    def test_the_zoom_range_is_the_products_then_the_flag_then_the_default_with_a_warning(self):
        project = self.project()
        for flag, expected in ((("--zoom", "zoom 3 to 5"), ("3", "5")), ((), ("12", "16"))):
            with self.subTest(flag=flag):
                self.assertEqual(self.build(project, *flag).returncode, 0)
                meta = self.read_archive(os.path.join(project, "tiles", "Mini.pmtiles"), zoom=int(expected[0]))[None]
                self.assertEqual((meta["minzoom"], meta["maxzoom"]), expected)
        script = os.path.join(project, "build_tiles.py")
        write(script, read(script).replace('PRODUCT_ZOOM = "zoom 12 to 16"', 'PRODUCT_ZOOM = "1:25000"'))
        result = self.build(project)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn("warning: no zoom range in the product (scale '1:25000'): tiles for zoom 10 to 16", result.stdout.decode("utf-8").splitlines())
        meta = self.read_archive(os.path.join(project, "tiles", "Mini.pmtiles"), zoom=10)[None]
        self.assertEqual((meta["minzoom"], meta["maxzoom"]), ("10", "16"))
        bad = self.build(project, "--zoom", "zoom 9 to 3")
        self.assertEqual(bad.returncode, 1)
        self.assertIn(f"error: --zoom 'zoom 9 to 3' is not {web_style.ZOOM_HINT}\n".encode("utf-8"), bad.stdout)

    def test_named_lines_are_joined_per_name_and_class_and_unnamed_ones_stay(self):
        project = self.project()
        from osgeo import ogr, osr
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(25833)
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        gpkg = os.path.join(project, "mini.gpkg")
        ds = ogr.Open(gpkg, 1)
        ds.DeleteLayer("roads")
        layer = ds.CreateLayer("roads", srs, ogr.wkbLineString)
        for field in ("name", "class"):
            layer.CreateField(ogr.FieldDefn(field, ogr.OFTString))
        for name, kind, wkt in (("Dorfstrasse", "road", "LINESTRING(400000 5800000,400500 5800000)"),
                                ("Dorfstrasse", "road", "LINESTRING(400500 5800000,401000 5800500)"),
                                ("Muehlweg", "track", "LINESTRING(401000 5800500,401500 5800500)"),
                                (None, "track", "LINESTRING(400000 5801000,400300 5801000)"),
                                ("", "track", "LINESTRING(400300 5801000,400600 5801000)")):
            feature = ogr.Feature(layer.GetLayerDefn())
            if name is not None:
                feature.SetField("name", name)
            feature.SetField("class", kind)
            feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
            layer.CreateFeature(feature)
        ds = layer = None
        sources = read(os.path.join(project, "data-sources.yaml"))
        sources = sources.replace("    fields:\n      class: String\n", "    fields:\n      name: String\n      class: String\n", 1)
        sources = sources.replace("        track: track\n      else: track\n", "        track: track\n      else: track\n    labels:\n      field: name\n      typography: typography.place\n", 1)
        write(os.path.join(project, "data-sources.yaml"), sources)
        result = self.build(project)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn("roads: 5 feature(s), 4 after joining the lines", result.stdout.decode("utf-8").splitlines())
        self.assertEqual(self.read_archive(os.path.join(project, "tiles", "Mini.pmtiles"))["roads"], ["mvt_id", "name", "class"])
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_sql")
        ds_roads = next(layer for layer in datasources.load(os.path.join(project, "data-sources.yaml"))["layers"] if layer["id"] == "roads")
        self.assertIn('ST_LineMerge(ST_Collect(geom))', build_tiles.merge_sql(ds_roads))
        self.assertIn('GROUP BY "name", "class"', build_tiles.merge_sql(ds_roads))
        self.assertIsNone(build_tiles.merge_sql({**ds_roads, "labels": None}), "no labels, no join")
        self.assertIsNone(build_tiles.merge_sql({**ds_roads, "geometry": "polygon"}), "only lines are joined")

    def test_a_layer_without_features_is_named_and_not_counted(self):
        project = self.project()
        sources = read(os.path.join(project, "data-sources.yaml"))
        write(os.path.join(project, "data-sources.yaml"), sources + "\n".join([
            "", "  - id: empty", "    file: mini.gpkg", "    layer: empty", "    geometry: polygon", "    fields:", "      name: String",
            "    crs: EPSG:25833", "    licence: CC0-1.0", "    attribution: x", "    resampling: none", "    fetch: x", "    prepare: x",
            "    content: water", ""]))
        result = self.build(project)
        self.assertEqual(result.returncode, 0, text(result))
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertIn("empty: 0 feature(s)", lines)
        self.assertIn("warning: layer empty has no features: it is not in the tiles", lines)
        self.assertTrue(lines[-1].endswith("Mini.pmtiles: 6 layers, zoom 12 to 16 (gdal)"), lines[-1])
        self.assertNotIn("empty", self.read_archive(os.path.join(project, "tiles", "Mini.pmtiles")))

    def test_a_field_the_file_lacks_is_named_and_no_archive_is_left(self):
        project = self.project()
        sources = read(os.path.join(project, "data-sources.yaml"))
        write(os.path.join(project, "data-sources.yaml"), sources.replace("      kind: String\n", "      kind: String\n      Gr\u00f6\u00dfe: String\n", 1))
        result = self.build(project)
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn("error: layer landcover: ", result.stdout.decode("utf-8"))
        self.assertIn("has no field 'Gr\u00f6\u00dfe' (the fields of data-sources.yaml are the contract)", result.stdout.decode("utf-8"))
        self.assertFalse(os.path.exists(os.path.join(project, "tiles", "Mini.pmtiles")))

    def test_an_unreadable_layer_and_an_unreadable_file_stop_with_a_message(self):
        project = self.project()
        sources = read(os.path.join(project, "data-sources.yaml"))
        write(os.path.join(project, "data-sources.yaml"), sources.replace("layer: water", "layer: lake", 1))
        result = self.build(project)
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn("error: layer water: cannot read 'lake' in ", result.stdout.decode("utf-8"))
        gone = run(os.path.join(project, "build_tiles.py"), "--data-sources", "nope.yaml", "--out", "tiles", cwd=project)
        self.assertEqual(gone.returncode, 2, text(gone))
        self.assertIn(b"cannot read nope.yaml: ", gone.stdout)

    def test_without_the_pmtiles_driver_it_exits_3_with_the_message_of_qgis_run_env(self):
        project = self.project()
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_driver")
        with mock.patch.object(build_tiles.qgis_run, "pmtiles_driver", return_value=False), mock.patch("builtins.print") as printed:
            code = build_tiles.main(["--engine", "gdal", "--data-sources", os.path.join(project, "data-sources.yaml"), "--out", os.path.join(project, "tiles")])
        self.assertEqual(code, 3)
        printed.assert_called_with(qgis_run.PMTILES_MISSING)
        self.assertIn("GDAL 3.8", qgis_run.PMTILES_MISSING)
        self.assertFalse(os.path.exists(os.path.join(project, "tiles")))

    # ---------------------------------------------------------------- the engines

    def build_without_tippecanoe(self, project: str, *more: str):
        """build_tiles.py on a PATH with no tool at all: tippecanoe is not found."""
        return self.build(project, *more, env={"PATH": ""})

    def test_tippecanoe_command_layers_and_zoom(self):
        build_tiles = load_file(os.path.join(self.project(), "build_tiles.py"), "kanevas_build_tiles_command")
        command = build_tiles.tippecanoe_command("/bin/tippecanoe", "tiles/Mini.pmtiles", [("roads", "w/0.geojsons"), ("water", "w/1.geojsons")],
                                                 (12, 16), "Mini", ())
        self.assertEqual(command, ["/bin/tippecanoe", "-o", "tiles/Mini.pmtiles", "--force", "-Z", "12", "-z", "16", "-n", "Mini", "-r1",
                                   "-L", "roads:w/0.geojsons", "-L", "water:w/1.geojsons"])
        flagged = build_tiles.tippecanoe_command("t", "x.pmtiles", [("a", "a.geojsons")], (3, 5), "n", ("--no-tile-size-limit",))
        self.assertEqual(flagged[-1], "--no-tile-size-limit", "the flags of the project come last")
        self.assertEqual(build_tiles.TIPPECANOE_FLAGS, (), "nothing is dropped unless the project says so")
        self.assertFalse([part for part in command if part.startswith(("--drop", "--coalesce"))])

    def test_auto_engine_falls_back_to_gdal(self):
        project = self.project()
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_auto")
        ds = datasources.load(os.path.join(project, "data-sources.yaml"))
        out = os.path.join(project, "tiles")
        with mock.patch.object(build_tiles.qgis_run, "tool", return_value=None) as tool:
            target, filled, engine = build_tiles.build(ds, project, out, (12, 16), log=lambda line: None, engine="auto")
        tool.assert_called_with("tippecanoe")
        self.assertEqual((engine, filled, os.path.isfile(target)), ("gdal", 6, True))
        result = self.build_without_tippecanoe(project, "--engine", "auto")           # and the whole script says which engine it used
        self.assertEqual(result.returncode, 0, text(result))
        self.assertTrue(result.stdout.decode("utf-8").splitlines()[-1].endswith("6 layers, zoom 12 to 16 (gdal)"), text(result))

    def test_engine_tippecanoe_missing_is_an_error(self):
        project = self.project()
        result = self.build_without_tippecanoe(project, "--engine", "tippecanoe")
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn(b"error: --engine tippecanoe: tippecanoe not found (install it, or use --engine auto or gdal)\n", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(project, "tiles", "Mini.pmtiles")))

    @unittest.skipUnless(qgis_run.tool("tippecanoe") and HAS_PMTILES, "tippecanoe not installed, or GDAL cannot read PMTiles to check the archive")
    def test_tippecanoe_builds_archive(self):
        project = self.project()
        result = self.build(project, "--engine", "tippecanoe")
        self.assertEqual(result.returncode, 0, text(result))
        path = os.path.join(project, "tiles", "Mini.pmtiles")
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertTrue(lines[-1].endswith("Mini.pmtiles: 6 layers, zoom 12 to 16 (tippecanoe)"), lines[-1])
        self.assertEqual(sorted(os.listdir(os.path.join(project, "tiles"))), ["Mini.pmtiles"], "the GeoJSONSeq files are gone")
        found = self.read_archive(path)
        meta = found.pop(None)
        self.assertEqual(meta["name"], "Mini")
        with open(path, "rb") as archive:                                                # the PMTiles v3 header: min and max zoom at byte 100 and 101
            header = archive.read(102)
        self.assertEqual((header[:7], header[100], header[101]), (b"PMTiles", 12, 16))
        self.assertEqual(sorted(found), ["landcover", "places", "roads", "sights", "streets", "water"], "the source layers are the layer ids")
        info = subprocess.run(["ogrinfo", "-so", "-ro", "-oo", "ZOOM_LEVEL=14", path], capture_output=True, text=True, timeout=60) \
            if shutil.which("ogrinfo") else None
        if info is not None:                                                             # ogrinfo, when installed, agrees
            self.assertEqual(info.returncode, 0, info.stderr)
            self.assertEqual(sorted(re.findall(r"^\d+: (\w+)", info.stdout, re.M)), sorted(found))
        self.assertEqual([name for name in found["landcover"] if name != "mvt_id"], ["kind"], "only the contract fields")
        self.assert_sights_in_place(path)

    @staticmethod
    def points_at(path: str, layer: str, zoom: int) -> set:
        """The distinct points of `layer` in the archive at `zoom`, as (name, x, y) with x and y rounded: a point near a tile edge
        is in the buffer of the next tile too, and counts once. Read with tippecanoe-decode when it is installed, else with OGR."""
        decode = shutil.which("tippecanoe-decode")
        if decode:
            tiles = json.loads(subprocess.run([decode, "-Z", str(zoom), "-z", str(zoom), path], capture_output=True, text=True,
                                              timeout=60, check=True).stdout)
            return {(feature["properties"].get("name"), *(round(value, 5) for value in feature["geometry"]["coordinates"]))
                    for tile in tiles["features"] for named in tile["features"] if named["properties"]["layer"] == layer
                    for feature in named["features"]}
        from osgeo import gdal
        gdal.UseExceptions()
        archive = gdal.OpenEx(path, gdal.OF_VECTOR, open_options=[f"ZOOM_LEVEL={zoom}"])
        return {(feature.GetField("name"), *(round(value) for value in feature.GetGeometryRef().Centroid().GetPoint_2D()))  # Web Mercator metres; the points are multi points
                for feature in archive.GetLayerByName(layer)}

    @unittest.skipUnless(qgis_run.tool("tippecanoe") and (shutil.which("tippecanoe-decode") or HAS_PMTILES),
                         "tippecanoe not installed, or neither tippecanoe-decode nor GDAL's PMTiles driver can read the archive")
    def test_tippecanoe_keeps_every_point_at_the_lowest_zoom(self):
        """tippecanoe thins points below the maximum zoom unless told otherwise (its drop rate, -r, is 2.5): the build gives -r1,
        so the lowest zoom of the archive has the points of the highest (in the mini fixture one of the two places went missing at 12)."""
        project = self.project()
        result = self.build(project, "--engine", "tippecanoe")
        self.assertEqual(result.returncode, 0, text(result))
        path = os.path.join(project, "tiles", "Mini.pmtiles")
        for layer in ("places", "sights"):
            with self.subTest(layer=layer):
                low, high = self.points_at(path, layer, 12), self.points_at(path, layer, 16)
                self.assertEqual(len(high), {"places": 2, "sights": 1}[layer], high)
                self.assertEqual(len(low), len(high), f"zoom 12 has {sorted(low)}, zoom 16 {sorted(high)}")

    @posix_only
    def test_tippecanoe_gets_the_flags_of_the_project_and_no_drop_by_default(self):
        project = self.project()
        bins = os.path.join(project, "bin")
        os.makedirs(bins)
        record = os.path.join(project, "record")
        fake_tool(bins, "tippecanoe", f'''echo "$@" > "{record}"
for argument in "$@"; do case "$argument" in *:*) [ -s "${{argument#*:}}" ] && echo seen >> "{record}.seen";; esac; done
: > "$2"
''')
        env = {"PATH": bins}
        self.assertEqual(self.build(project, "--engine", "tippecanoe", env=env).returncode, 0)
        asked = read(record)
        self.assertNotIn("--drop", asked)
        self.assertNotIn("--coalesce", asked)
        self.assertEqual(read(record + ".seen").split(), ["seen"] * 6, "every layer's GeoJSONSeq had features while tippecanoe ran")
        files = [part.split(":", 1)[1] for part in asked.split() if ":" in part]
        self.assertEqual(len(files), 6)
        self.assertFalse([name for name in files if os.path.exists(name)], "and was removed afterwards")
        script = os.path.join(project, "build_tiles.py")
        write(script, read(script).replace("TIPPECANOE_FLAGS = ()", 'TIPPECANOE_FLAGS = ("--no-tile-size-limit", "-r2.5")'))
        self.assertEqual(self.build(project, "--engine", "tippecanoe", env=env).returncode, 0)
        self.assertEqual(read(record).split()[-2:], ["--no-tile-size-limit", "-r2.5"], read(record))

    @posix_only
    def test_a_failing_tippecanoe_gives_its_first_line_and_the_hint_and_leaves_no_archive(self):
        project = self.project()
        bins = os.path.join(project, "bin")
        os.makedirs(bins)
        fake_tool(bins, "tippecanoe", '''printf 'For layer 0, using name "roads"\\nRead 0.00 million features\\r  10.0%%  5/17/10  \\rtile 6/34/21 size is 892929 with detail 12, >500000\\n' >&2
echo "tippecanoe: No zoom levels were successfully written" >&2
: > "$2"
exit 110
''')
        result = self.build(project, "--engine", "tippecanoe", env={"PATH": bins})
        self.assertEqual(result.returncode, 1, text(result))
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertEqual(lines[-2], "error: tippecanoe failed: tile 6/34/21 size is 892929 with detail 12, >500000")
        self.assertIn("TIPPECANOE_FLAGS", lines[-1])
        self.assertIn("project decision", lines[-1])
        self.assertFalse(os.path.exists(os.path.join(project, "tiles", "Mini.pmtiles")))

    def test_the_complaint_is_the_line_that_looks_like_a_failure_else_the_last_one(self):
        build_tiles = load_file(os.path.join(self.project(), "build_tiles.py"), "kanevas_build_tiles_complaint")
        progress = "Read 0.00 million features\r  10.0%  5/17/10  \r"
        for stderr, expected in (
                (progress + 'For layer 0, using name "a"\nDid not read any valid geometries\n', "Did not read any valid geometries"),
                ('tile 6/34/21 size is 892929 with detail 12, >500000\ntile 6/34/21 size is 892926 with detail 11, >500000\n'
                 'could not make tile 6/34/21 small enough\ntippecanoe: No zoom levels were successfully written\n',
                 "tile 6/34/21 size is 892929 with detail 12, >500000"),
                (progress + 'For layer 0, using name "a"\nsomething odd\nmore of it\n', "more of it"),
                (progress, "no message"), ("", "no message")):
            with self.subTest(stderr=stderr[-40:]):
                self.assertEqual(build_tiles.first_complaint(stderr), expected)

    @unittest.skipUnless(qgis_run.tool("tippecanoe"), "tippecanoe not installed")
    def test_the_complaint_of_the_real_tippecanoe_is_the_failure_and_not_a_harmless_line(self):
        project = self.project()
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_real")
        empty = os.path.join(project, "empty.geojsons")
        write(empty, "")                                                                  # no input: it names a layer, then says what is wrong
        no_input = subprocess.run(build_tiles.tippecanoe_command(qgis_run.tool("tippecanoe"), os.path.join(project, "x.pmtiles"), [("a", empty)],
                                                                  (1, 2), "a", ()), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertNotEqual(no_input.returncode, 0)
        self.assertEqual(build_tiles.first_complaint(no_input.stderr), "Did not read any valid geometries")
        write(os.path.join(project, "build_tiles.py"), read(os.path.join(project, "build_tiles.py")).replace("TIPPECANOE_FLAGS = ()", 'TIPPECANOE_FLAGS = ("-M", "100")'))
        result = self.build(project, "--engine", "tippecanoe")                            # no tile fits into 100 bytes, and nothing may be dropped
        self.assertEqual(result.returncode, 1, text(result))
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertRegex(lines[-2], r"^error: tippecanoe failed: tile \d+/\d+/\d+ size is \d+ .*>100$")
        self.assertIn("TIPPECANOE_FLAGS", lines[-1])
        self.assertFalse(os.path.exists(os.path.join(project, "tiles", "Mini.pmtiles")))

    @posix_only
    def test_tippecanoe_never_waits_for_input(self):                     # without a layer on its command line it reads stdin: here an open pipe
        project = self.project()
        bins = os.path.join(project, "bin")
        os.makedirs(bins)
        fake_tool(bins, "tippecanoe", '''read -r line && { echo "tippecanoe read its stdin" >&2; exit 1; }
: > "$2"
''')
        argv = [sys.executable, os.path.join(project, "build_tiles.py"), "--data-sources", "data-sources.yaml", "--out", "tiles", "--engine", "tippecanoe"]
        with subprocess.Popen(argv, cwd=project, env={**os.environ, "PROJ_DEBUG": "0", "PATH": bins}, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                code = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                process.kill()
                self.fail("build_tiles.py waits: tippecanoe has an open stdin")
            self.assertEqual(code, 0, process.stdout.read().decode("utf-8", "replace"))

    def only_empty_layer(self, project: str):
        """data-sources.yaml with the one layer `water`, read from the GeoPackage's empty layer."""
        ds = datasources.load(os.path.join(project, "data-sources.yaml"))
        water = next(layer for layer in ds["layers"] if layer["id"] == "water")
        return {**ds, "layers": [{**water, "layer": "empty"}]}

    @posix_only
    def test_when_no_layer_has_features_both_engines_stop_with_one_line(self):
        project = self.project()
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_nothing")
        ds = self.only_empty_layer(project)
        bins = os.path.join(project, "bin")
        os.makedirs(bins)
        record = os.path.join(project, "ran")
        fake_tool(bins, "tippecanoe", f'echo ran > "{record}"\n')
        for engine in ("gdal", "tippecanoe"):
            with self.subTest(engine=engine), mock.patch.object(build_tiles.qgis_run, "tool", return_value=os.path.join(bins, "tippecanoe")):
                with self.assertRaises(build_tiles.Stop) as stopped:
                    build_tiles.build(ds, project, os.path.join(project, "tiles"), (12, 16), log=lambda line: None, engine=engine)
                self.assertEqual((stopped.exception.code, stopped.exception.lines),
                                 (1, ("error: no layer has features: there are no tiles to make",)))
        self.assertFalse(os.path.exists(record), "tippecanoe is not run without a layer")
        self.assertFalse(os.path.exists(os.path.join(project, "tiles", "Mini.pmtiles")))

    def test_a_layer_id_with_a_colon_is_refused_for_tippecanoe(self):
        project = self.project()
        build_tiles = load_file(os.path.join(project, "build_tiles.py"), "kanevas_build_tiles_colon")
        ds = datasources.load(os.path.join(project, "data-sources.yaml"))
        ds["layers"][0]["id"] = "a:b"
        with mock.patch.object(build_tiles.qgis_run, "tool", return_value="/bin/tippecanoe"):
            with self.assertRaises(build_tiles.Stop) as stopped:
                build_tiles.build(ds, project, os.path.join(project, "tiles"), (12, 16), log=lambda line: None, engine="tippecanoe")
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("error: layer 'a:b': an id with ':' cannot be passed to tippecanoe", stopped.exception.lines[0])
        self.assertIn("--engine gdal", stopped.exception.lines[0])

    def test_the_name_of_the_archive_is_a_file_name(self):
        project = self.project()
        sources = read(os.path.join(project, "data-sources.yaml"))
        for bad in ("../x", "a/b", ".hidden"):
            with self.subTest(name=bad):
                write(os.path.join(project, "data-sources.yaml"), sources.replace("name: Mini", f"name: {json.dumps(bad)}", 1))
                result = self.build(project)
                self.assertEqual(result.returncode, 1, text(result))
                self.assertIn(b"error: project.name ", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x.pmtiles")))


# ---------------------------------------------------------------- glyphs

DEJAVU = {"regular": "DejaVuSans.ttf", "bold_italic": "DejaVuSans-BoldOblique.ttf"}


def dejavu_files():
    """{key: path} of the two DejaVu Sans files the glyph test needs, found by fc-list; None when they are not installed."""
    listed = qgis_run.tool("fc-list")
    if not listed:
        return None
    out = subprocess.run([listed, ":family=DejaVu Sans", "file"], capture_output=True).stdout.decode("utf-8", "replace")
    paths = [line.rsplit(":", 1)[0].strip() for line in out.splitlines()]
    found = {key: next((p for p in paths if os.path.basename(p) == name), None) for key, name in DEJAVU.items()}
    return found if all(found.values()) else None


def tokens_with_faces(tmp: str, families: list) -> str:
    """The mini tokens with these typography tokens (family, weight, style) in place of the one it has."""
    data = json.loads(read(TOKENS))
    place = data["typography"]["place"]
    data["typography"] = {}
    for index, (family, weight, style) in enumerate(families):
        token = json.loads(json.dumps(place))
        token["$value"]["fontFamily"] = [family, "sans-serif"]
        token["$value"]["fontWeight"] = weight
        if style:
            token["$value"]["fontStyle"] = style
        data["typography"][f"face{index}"] = token
    path = os.path.join(tmp, "tokens.json")
    write(path, json.dumps(data, ensure_ascii=False))
    shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(tmp, "symbols"), dirs_exist_ok=True)
    return path


class GlyphsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-glyphs-")
        self.project = os.path.join(self.tmp, "project")
        scaffold_web(self.project)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def glyphs(self, *argv: str, env: dict = None):
        return run(os.path.join(self.project, "build_glyphs.py"), *argv, cwd=self.project, env=env)

    @needs_glyph_tool
    def test_glyphs_per_font_stack(self):
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        tokens = tokens_with_faces(self.tmp, [("DejaVu Sans", 400, None), ("DejaVu Sans", 700, "italic"), ("DejaVu Sans", 400, None)])
        T = tokens_io.load(tokens)
        stacks = [web_style.font_stack(token)[0] for token in T.design("typography").values()]
        self.assertEqual(stacks, ["DejaVu Sans Regular", "DejaVu Sans Bold Italic", "DejaVu Sans Regular"], "what the style asks for")
        for argv in (["--fonts", os.path.dirname(fonts["regular"])], []):               # a folder of fonts, then the installed fonts
            with self.subTest(argv=argv):
                out = os.path.join(self.tmp, "glyphs")
                shutil.rmtree(out, ignore_errors=True)
                result = self.glyphs("--tokens", tokens, "--out", out, *argv)
                self.assertEqual(result.returncode, 0, text(result))
                self.assertEqual(sorted(os.listdir(out)), ["DejaVu Sans Bold Italic", "DejaVu Sans Regular"], "one folder for each stack, once")
                for stack in ("DejaVu Sans Bold Italic", "DejaVu Sans Regular"):
                    ranges = [name for name in os.listdir(os.path.join(out, stack)) if name.endswith(".pbf")]    # a licence may lie beside them
                    self.assertEqual(len(ranges), 256, stack)
                    self.assertIn("0-255.pbf", ranges)
                    self.assertGreater(os.path.getsize(os.path.join(out, stack, "0-255.pbf")), 100)
                lines = result.stdout.decode("utf-8").splitlines()
                self.assertIn("glyphs/DejaVu Sans Regular: 256 ranges", lines)
                self.assertEqual(lines[-1], f"→ {out}: 2 font(s)")
        bold = os.path.join(self.tmp, "glyphs", "DejaVu Sans Bold Italic", "0-255.pbf")
        regular = os.path.join(self.tmp, "glyphs", "DejaVu Sans Regular", "0-255.pbf")
        self.assertNotEqual(read_bytes(bold), read_bytes(regular), "the bold italic is its own face, not the regular one")

    def test_the_face_is_read_from_the_font_file_not_from_its_name(self):
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        build_glyphs = load_file(os.path.join(self.project, "build_glyphs.py"), "kanevas_build_glyphs_face")
        self.assertEqual(build_glyphs.read_face(fonts["bold_italic"])[1:], (700, 5, True))
        self.assertEqual(build_glyphs.read_face(fonts["regular"])[1:], (400, 5, False))
        self.assertIn("DejaVu Sans", build_glyphs.read_face(fonts["regular"])[0])
        self.assertIsNone(build_glyphs.read_face(os.path.join(TEMPLATE, "serve.py")), "a Python file is no font")
        folder = os.path.dirname(fonts["regular"])
        self.assertEqual(build_glyphs.font_file("DejaVu Sans", 700, True, folder), fonts["bold_italic"])
        self.assertEqual(os.path.basename(build_glyphs.font_file("dejavu sans", 400, False, folder)), "DejaVuSans.ttf", "not the condensed face")
        self.assertIsNone(build_glyphs.font_file("DejaVu Sans", 900, False, folder))

    @posix_only
    def test_a_missing_font_is_named_and_the_others_are_made(self):
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        bins = os.path.join(self.tmp, "bin")
        os.makedirs(bins)
        # a glyph builder that writes one range file into a folder named like the font file: what the real one does
        fake_tool(bins, "build_pbf_glyphs", 'mkdir -p "$2/Made" && echo x > "$2/Made/0-255.pbf"\n')
        tokens = tokens_with_faces(self.tmp, [("DejaVu Sans", 400, None), ("Nofont Gr\u00f6\u00dfe", 700, "italic")])
        out = os.path.join(self.tmp, "glyphs")
        result = self.glyphs("--tokens", tokens, "--out", out, "--fonts", os.path.dirname(fonts["regular"]),
                             env={"PATH": bins + os.pathsep + os.environ["PATH"]})
        self.assertEqual(result.returncode, 1, text(result))
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertIn("missing font: Nofont Gr\u00f6\u00dfe Bold Italic", lines)
        self.assertIn("error: 1 font(s) not found, no glyphs for them: install them or give --fonts DIR with their files", lines)
        self.assertEqual(os.listdir(out), ["DejaVu Sans Regular"], "the font that was found is made")

    @posix_only
    def test_the_font_licence_goes_next_to_the_glyphs_or_is_named_as_not_checked(self):          # R27
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        bins, folder = os.path.join(self.tmp, "bin"), os.path.join(self.tmp, "fonts")
        os.makedirs(bins)
        os.makedirs(folder)
        fake_tool(bins, "build_pbf_glyphs", 'mkdir -p "$2/Made" && echo x > "$2/Made/0-255.pbf"\n')
        shutil.copy(fonts["regular"], folder)
        tokens = tokens_with_faces(self.tmp, [("DejaVu Sans", 400, None)])
        out = os.path.join(self.tmp, "glyphs")
        env = {"PATH": bins + os.pathsep + os.environ["PATH"]}
        alone = self.glyphs("--tokens", tokens, "--out", out, "--fonts", folder, env=env)
        self.assertEqual(alone.returncode, 0, text(alone))
        self.assertIn("not checked: licence of DejaVu Sans Regular (not found next to the font file)", alone.stdout.decode("utf-8").splitlines())
        self.assertEqual(os.listdir(os.path.join(out, "DejaVu Sans Regular")), ["0-255.pbf"])
        write(os.path.join(folder, "OFL.txt"), "SIL Open Font License 1.1\n")
        write(os.path.join(folder, "license"), "the font's own terms\n")
        write(os.path.join(folder, "README.md"), "not a licence\n")
        os.makedirs(os.path.join(folder, "LICENSES"))                           # a folder is no licence file
        shutil.copy(fonts["regular"], os.path.join(folder, "LicensePlate.otf"))       # a font file is no licence, whatever its name
        found = self.glyphs("--tokens", tokens, "--out", out, "--fonts", folder, env=env)
        self.assertEqual(found.returncode, 0, text(found))
        self.assertNotIn(b"not checked: licence", found.stdout)
        lines = found.stdout.decode("utf-8").splitlines()
        for name in ("OFL.txt", "license"):                                     # each copy is named, with where it came from
            self.assertIn(f"glyphs/DejaVu Sans Regular: licence {name} (from {folder})", lines)
        self.assertEqual(sorted(os.listdir(os.path.join(out, "DejaVu Sans Regular"))), ["0-255.pbf", "OFL.txt", "license"])
        self.assertEqual(read(os.path.join(out, "DejaVu Sans Regular", "OFL.txt")), "SIL Open Font License 1.1\n")

    @posix_only
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads every file")
    def test_a_licence_file_that_cannot_be_read_is_named_as_not_checked(self):
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        bins, folder = os.path.join(self.tmp, "bin"), os.path.join(self.tmp, "fonts")
        os.makedirs(bins)
        os.makedirs(folder)
        fake_tool(bins, "build_pbf_glyphs", 'mkdir -p "$2/Made" && echo x > "$2/Made/0-255.pbf"\n')
        shutil.copy(fonts["regular"], folder)
        write(os.path.join(folder, "OFL.txt"), "SIL Open Font License 1.1\n")
        os.chmod(os.path.join(folder, "OFL.txt"), 0)
        try:
            result = self.glyphs("--tokens", tokens_with_faces(self.tmp, [("DejaVu Sans", 400, None)]),
                                 "--out", os.path.join(self.tmp, "glyphs"), "--fonts", folder,
                                 env={"PATH": bins + os.pathsep + os.environ["PATH"]})
        finally:
            os.chmod(os.path.join(folder, "OFL.txt"), 0o644)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertIn("not checked: licence of DejaVu Sans Regular (OFL.txt cannot be read: Permission denied)",
                      result.stdout.decode("utf-8").splitlines())

    @posix_only
    def test_the_default_tokens_are_the_ones_the_project_was_made_for(self):
        bins = os.path.join(self.tmp, "bin")
        os.makedirs(bins)
        os.makedirs(os.path.join(self.tmp, "fonts"))
        fake_tool(bins, "build_pbf_glyphs", "exit 0\n")
        result = self.glyphs("--out", os.path.join(self.tmp, "glyphs"), "--fonts", os.path.join(self.tmp, "fonts"),
                             env={"PATH": bins + os.pathsep + os.environ["PATH"]})
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn(b"missing font: DejaVu Sans Regular\n", result.stdout, "the typography of the project's own tokens")

    @posix_only
    def test_no_glyph_builder_turns_labels_off(self):
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        env = {"PATH": empty, "HOME": self.tmp, "KANEVAS_NO_QGIS": "1"}
        result = self.glyphs("--tokens", TOKENS, "--out", os.path.join(self.tmp, "glyphs"), env=env)
        self.assertEqual(result.returncode, 3, text(result))
        self.assertIn(b"no glyph builder: install build_pbf_glyphs", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "glyphs")))
        # and the style written without a builder has no text layers (E5: switched off loudly, only build_assets writes the style)
        build = run(os.path.join(SCRIPTS, "build_assets.py"), TOKENS, "--out", os.path.join(self.tmp, "build"), "--data-sources",
                    os.path.join(MINI, "data-sources.yaml"), env=env)
        self.assertEqual(build.returncode, 0, text(build))
        self.assertIn(b"\nlabels off: no glyph builder\n", build.stdout)
        style = json.loads(read(os.path.join(self.tmp, "build", "maplibre-style.json")))
        self.assertEqual([layer for layer in style["layers"] if "text-field" in layer.get("layout", {})], [])
        self.assertNotIn("glyphs", style)

    @posix_only
    def test_npx_is_the_fallback_glyph_builder_and_runs_fontnik(self):
        fonts = dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        bins = os.path.join(self.tmp, "bin")
        os.makedirs(bins)
        log = os.path.join(self.tmp, "npx.log")
        fake_tool(bins, "npx", f'echo "$@" > "{log}"\nfor last; do :; done\nmkdir -p "$last" && echo x > "$last/0-255.pbf"\n')
        out = os.path.join(self.tmp, "glyphs")
        env = {"PATH": bins + os.pathsep + "/usr/bin" + os.pathsep + "/bin", "HOME": self.tmp}                               # no build_pbf_glyphs, only the fake npx
        tokens = tokens_with_faces(self.tmp, [("DejaVu Sans", 400, None)])
        result = self.glyphs("--tokens", tokens, "--out", out, "--fonts", os.path.dirname(fonts["regular"]), env=env)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertEqual([name for name in os.listdir(os.path.join(out, "DejaVu Sans Regular")) if name.endswith(".pbf")], ["0-255.pbf"])
        self.assertRegex(read(log), r"^--yes -p fontnik@0\.7\.7 build-glyphs \S+DejaVuSans\.ttf \S+\n$")

    def test_a_legacy_tokens_file_is_refused_like_build_assets_does(self):
        data = json.loads(read(TOKENS))
        del data["$extensions"]["de.sternprodukt"]["formatVersion"]
        legacy = os.path.join(self.tmp, "legacy.json")
        write(legacy, json.dumps(data))
        result = self.glyphs("--tokens", legacy, "--out", os.path.join(self.tmp, "glyphs"))
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn(b"*Migrating a project*", result.stdout)
        self.assertEqual(self.glyphs("--tokens", os.path.join(self.tmp, "none.json"), "--out", "x").returncode, 2)


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


if __name__ == "__main__":
    unittest.main()
