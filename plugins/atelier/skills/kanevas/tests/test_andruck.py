"""andruck.py: render several commits of a map project and show what changed between neighbours as a proof folder.

Run: python3 -m unittest tests.test_andruck -v   (from the skill folder)

Every test makes a git repository of its own in /tmp whose "map" is a PNG that a small script (make.py, committed in each commit)
writes from a line in spec.txt: `W H R G B` is the sheet size and its colour, an optional `X Y W H R G B` adds a square. So the
build needs no QGIS; the command does (its image diff is Qt's, QImage), the tests that run it skip without. The functions of the
diff are run in QGIS's Python through run_qgis. TMPDIR is a folder of the test, and it must be empty again after every run:
that is the check that the temporary checkouts are removed, also after a failed build.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `html.parser.HTMLParser` is a
SAX-style parser (a Nokogiri::XML::SAX::Document); `with self.assertRaises(E):` is `assert_raises(E) { … }`.
"""
import html.parser
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import SCRIPTS, needs_qgis, run_qgis  # noqa: E402
import qgis_run  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "andruck.py")
PDFTOPPM = qgis_run.tool("pdftoppm")

MAKE_PNG = '''
import os, struct, sys, zlib
data = [int(n) for n in open("spec.txt", encoding="utf-8").read().split()]
w, h, bg = data[0], data[1], data[2:5]
sq = data[5:12]
if not os.path.isfile(os.path.join("data", "prepared", "marker.txt")):
    sys.exit("no shared data: data/prepared/marker.txt")
rows = b""
for y in range(h):
    rows += b"\\0"
    for x in range(w):
        inside = sq and sq[0] <= x < sq[0] + sq[2] and sq[1] <= y < sq[1] + sq[3]
        rows += bytes(sq[4:7] if inside else bg)
def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
os.makedirs("export", exist_ok=True)
with open("export/map.png", "wb") as f:
    f.write(b"\\x89PNG\\r\\n\\x1a\\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
'''

MAKE_PDF = '''
import os
os.makedirs("export", exist_ok=True)
body = "1 0 0 rg 0 0 36 72 re f"
objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
           "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] /Contents 4 0 R >>",
           f"<< /Length {len(body)} >>\\nstream\\n{body}\\nendstream"]
out = "%PDF-1.4\\n"
offsets = []
for number, text in enumerate(objects, 1):
    offsets.append(len(out))
    out += f"{number} 0 obj\\n{text}\\nendobj\\n"
xref = len(out)
out += "xref\\n0 5\\n0000000000 65535 f \\n" + "".join(f"{o:010d} 00000 n \\n" for o in offsets)
out += f"trailer\\n<< /Size 5 /Root 1 0 R >>\\nstartxref\\n{xref}\\n%%EOF\\n"
open("export/map.pdf", "w", encoding="ascii").write(out)
'''


def git(repo: str, *args: str) -> str:
    result = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
                             "-C", repo, *args], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def make_repo(folder: str, specs: list, subjects: list | None = None, script: str = MAKE_PNG) -> tuple:
    """A repository in `folder` with one commit per spec line; (repo, [short hashes in order]). data/prepared/ is not in it."""
    repo = os.path.join(folder, "projekt")
    os.makedirs(os.path.join(repo, "data", "prepared"))
    git(repo, "init", "-q", "-b", "main")
    with open(os.path.join(repo, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("data/prepared/\n")
    with open(os.path.join(repo, "data", "prepared", "marker.txt"), "w", encoding="utf-8") as f:
        f.write("shared\n")
    with open(os.path.join(repo, "make.py"), "w", encoding="utf-8") as f:
        f.write(script)
    shorts = []
    for number, spec in enumerate(specs):
        with open(os.path.join(repo, "spec.txt"), "w", encoding="utf-8") as f:
            f.write(spec + "\n")
        git(repo, "add", ".gitignore", "make.py", "spec.txt")
        git(repo, "commit", "-q", "--allow-empty", "--allow-empty-message", "-m", subjects[number] if subjects else f"commit {number}")
        shorts.append(git(repo, "rev-parse", "--short", "HEAD"))
    return repo, shorts


def png_bytes(w: int, h: int, pixel) -> bytes:
    """A PNG of w x h; pixel(x, y) → (r, g, b)."""
    rows = b"".join(b"\0" + b"".join(bytes(pixel(x, y)) for x in range(w)) for y in range(h))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class Run:
    """One run of andruck.py with its own TMPDIR; `.tmpdir` must be empty afterwards."""

    def __init__(self, test, repo: str, *args: str, env: dict | None = None):
        self.tmpdir = tempfile.mkdtemp(prefix="andruck-tmp-")
        test.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        result = subprocess.run([sys.executable, SCRIPT, *args], cwd=repo, capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "TMPDIR": self.tmpdir, **(env or {})})
        self.code, self.out, self.err = result.returncode, result.stdout, result.stderr
        self.lines = self.out.splitlines()
        test.assertNotIn("Traceback", self.err)

    def left_over(self) -> list:
        return os.listdir(self.tmpdir)


class DiffTest(unittest.TestCase):
    """The pixel diff, run in QGIS's Python (QImage)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="andruck-diff-")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def write(self, name: str, w: int, h: int, pixel) -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(png_bytes(w, h, pixel))
        return path

    def diff(self, a: str, b: str) -> dict:
        code, out, err = run_qgis("import json, andruck\nr = andruck.diff_images(sys.argv[1], sys.argv[2], sys.argv[3])\n"
                                  "print(json.dumps(r))\n", a, b, os.path.join(self.tmp, "diff.png"))
        self.assertEqual(code, 0, err)
        return json.loads(out.strip().splitlines()[-1])

    @needs_qgis
    def test_identical_images_zero_diff(self):
        a = self.write("a.png", 40, 30, lambda x, y: (200, 210, 220))
        b = self.write("b.png", 40, 30, lambda x, y: (200, 210, 220))
        self.assertEqual(self.diff(a, b), {"changed": 0, "total": 1200, "bbox": None})

    @needs_qgis
    def test_changed_square_found_with_bbox(self):
        a = self.write("a.png", 40, 30, lambda x, y: (255, 255, 255))
        b = self.write("b.png", 40, 30, lambda x, y: (255, 0, 0) if 10 <= x < 18 and 5 <= y < 11 else (255, 255, 255))
        result = self.diff(a, b)
        self.assertEqual(result, {"changed": 48, "total": 1200, "bbox": {"x": 10, "y": 5, "width": 8, "height": 6}})
        from_png = self.red_pixels(os.path.join(self.tmp, "diff.png"))
        self.assertEqual(from_png, 48)

    def red_pixels(self, path: str) -> int:
        code, out, err = run_qgis(
            "from qgis.PyQt.QtGui import QImage\nimg = QImage(sys.argv[1])\n"
            "n = sum(1 for y in range(img.height()) for x in range(img.width()) if img.pixelColor(x, y).name() == '#ff0000')\n"
            "print(n)\n", path)
        self.assertEqual(code, 0, err)
        return int(out.strip().splitlines()[-1])

    @needs_qgis
    def test_a_channel_must_differ_by_more_than_5_percent(self):
        """5 % of 255 is 12.75: a channel off by 12 is the same, off by 13 is changed (one channel is enough)."""
        base = self.write("base.png", 10, 10, lambda x, y: (100, 100, 100))
        near = self.write("near.png", 10, 10, lambda x, y: (100, 112, 100))
        far = self.write("far.png", 10, 10, lambda x, y: (100, 100, 87) if x < 2 else (100, 100, 100))
        self.assertEqual(self.diff(base, near)["changed"], 0)
        self.assertEqual(self.diff(base, far), {"changed": 20, "total": 100, "bbox": {"x": 0, "y": 0, "width": 2, "height": 10}})

    @needs_qgis
    def test_images_of_two_sizes_have_no_diff(self):
        a = self.write("a.png", 40, 30, lambda x, y: (1, 2, 3))
        b = self.write("b.png", 40, 31, lambda x, y: (1, 2, 3))
        target = os.path.join(self.tmp, "no-diff.png")
        code, out, err = run_qgis("import andruck\nprint(andruck.diff_images(sys.argv[1], sys.argv[2], sys.argv[3]))\n", a, b, target)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "None")
        self.assertFalse(os.path.exists(target))


@needs_qgis
class CommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="andruck-cmd-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def repo(self, specs=("40 30 255 255 255", "40 30 255 255 255", "40 30 255 255 255 10 5 8 6 255 0 0"), subjects=None, script=MAKE_PNG):
        return make_repo(self.tmp, list(specs), subjects, script)

    def andruck(self, repo: str, commits: list, *extra: str, build: str = "python3 make.py", env: dict | None = None):
        out = os.path.join(self.tmp, "mappe")
        return Run(self, repo, "--commits", *commits, "--build", build, "--png", "export/map.png", "--share", "data/prepared",
                   "--out", out, *extra, env=env), out

    def test_andruck_uses_no_worktree(self):
        repo, shorts = self.repo()
        run, _ = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertEqual(len(git(repo, "worktree", "list").splitlines()), 1)
        self.assertEqual(run.left_over(), [])
        self.assertEqual(os.listdir(os.path.join(repo, "data", "prepared")), ["marker.txt"])       # the shared folder stays as it was

    def test_the_lines_and_the_numbers(self):
        repo, shorts = self.repo(subjects=["fest", "gleich", "Quadrat"])
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        a, b, c = shorts
        self.assertEqual(run.lines, [
            f"built {a} fest (40x30)", f"built {b} gleich (40x30)", f"built {c} Quadrat (40x30)",
            f"{a} → {b}: identical", f"{b} → {c}: 48 of 1200 px differ (4.00 %), box 8x6+10+5",
            f"wrote {out}{os.sep}index.html and report.json (3 commits, 2 pairs)"])
        with open(os.path.join(out, "report.json"), encoding="utf-8") as f:
            report = json.load(f)
        self.assertEqual([c["short"] for c in report["commits"]], shorts)
        self.assertEqual([c["subject"] for c in report["commits"]], ["fest", "gleich", "Quadrat"])
        self.assertEqual(report["pairs"][0]["changed"], 0)
        self.assertEqual(report["pairs"][1]["changed"], 48)
        self.assertEqual(report["pairs"][1]["bbox"], {"x": 10, "y": 5, "width": 8, "height": 6})
        self.assertAlmostEqual(report["pairs"][1]["share"], 0.04)
        self.assertEqual(report["mode"], "png")
        self.assertNotIn(self.tmp, json.dumps(report))                       # nothing of this machine in the report

    def test_failed_build_exits_nonzero(self):
        repo, shorts = self.repo()
        run, out = self.andruck(repo, shorts, build="python3 -c \"import sys; print('the log of the build'); sys.exit(3)\"")
        self.assertEqual(run.code, 1, run.out)
        self.assertIn(f"error: the build failed for {shorts[0]} (exit 3)", run.lines)
        self.assertIn("the log of the build", run.lines)
        self.assertEqual(run.left_over(), [])                                # removed also after a failure
        self.assertFalse(os.path.exists(os.path.join(out, "index.html")))

    def test_a_build_without_the_shared_folder_fails_with_its_log(self):
        repo, shorts = self.repo()
        out = os.path.join(self.tmp, "mappe")
        run = Run(self, repo, "--commits", *shorts, "--build", "python3 make.py", "--png", "export/map.png", "--out", out)
        self.assertEqual(run.code, 1)
        self.assertIn("no shared data: data/prepared/marker.txt", run.out)
        self.assertEqual(run.left_over(), [])

    def test_a_build_that_writes_no_image_is_an_error(self):
        repo, shorts = self.repo()
        run, _ = self.andruck(repo, shorts, build="python3 -c pass")
        self.assertEqual(run.code, 1)
        self.assertIn(f"error: the build of {shorts[0]} wrote no export/map.png", run.lines)
        self.assertEqual(run.left_over(), [])

    def test_a_commit_that_does_not_exist_stops_before_any_build(self):
        repo, shorts = self.repo()
        run, out = self.andruck(repo, [shorts[0], "nicht-da"], build="python3 -c \"open('/nonexistent/x','w')\"")
        self.assertEqual(run.code, 1)
        self.assertEqual(run.lines, ["error: no commit nicht-da"])
        self.assertFalse(os.path.exists(out))

    def test_a_commit_without_a_subject_is_built_and_shown(self):
        repo, shorts = self.repo(subjects=["first", "", "third"])
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertIn(f"built {shorts[1]} (no subject) (40x30)", run.lines)
        with open(os.path.join(out, "report.json"), encoding="utf-8") as f:
            self.assertEqual([commit["subject"] for commit in json.load(f)["commits"]], ["first", "(no subject)", "third"])
        with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
            self.assertIn(f"<code>{shorts[1]}</code> (no subject)", f.read())

    def test_a_write_that_fails_is_an_error_line(self):
        repo, shorts = self.repo()
        elsewhere = os.path.join(self.tmp, "mappe")
        for what, blocked, wanted in (("the proof folder is a file", elsewhere, f"error: cannot write {elsewhere}: "),
                                      ("index.html is a folder", os.path.join(elsewhere, "index.html"),
                                       f"error: cannot write {os.path.join(elsewhere, 'index.html')}: "),
                                      ("an image is a folder", os.path.join(elsewhere, f"1-{shorts[0]}.png"),
                                       f"error: cannot write {os.path.join(elsewhere, f'1-{shorts[0]}.png')}: ")):
            with self.subTest(what):
                shutil.rmtree(elsewhere, ignore_errors=True)
                if os.path.isfile(elsewhere):
                    os.remove(elsewhere)
                if blocked == elsewhere:
                    open(elsewhere, "w", encoding="utf-8").close()
                else:
                    os.makedirs(blocked)
                run, _ = self.andruck(repo, shorts)
                self.assertEqual(run.code, 1, run.out + run.err)
                self.assertEqual(len(run.lines) and run.lines[-1][:len(wanted)], wanted)           # the OS words the rest
                self.assertEqual(run.left_over(), [])

    def test_not_a_repository_is_an_error(self):
        folder = os.path.join(self.tmp, "kein-git")
        os.makedirs(folder)
        run = Run(self, folder, "--commits", "HEAD", "--build", "true", "--png", "x.png", "--out", os.path.join(self.tmp, "m"))
        self.assertEqual((run.code, run.lines), (1, ["error: not a git repository"]))

    def test_images_of_two_sizes_are_shown_without_a_diff(self):
        repo, shorts = self.repo(specs=["40 30 255 255 255", "40 31 255 255 255"])
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertIn(f"{shorts[0]} → {shorts[1]}: sizes differ (40x30, 40x31), no diff", run.lines)
        with open(os.path.join(out, "report.json"), encoding="utf-8") as f:
            self.assertIsNone(json.load(f)["pairs"][0]["changed"])
        self.assertFalse([n for n in os.listdir(out) if n.startswith("diff-")])

    def test_one_commit_has_no_pairs(self):
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertEqual(run.lines[-1], f"wrote {out}{os.sep}index.html and report.json (1 commit, 0 pairs)")

    def test_index_html_links_all_images(self):
        repo, shorts = self.repo()
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
            text = f.read()

        class Images(html.parser.HTMLParser):
            def __init__(self):
                super().__init__()
                self.sources, self.tags = [], []

            def handle_starttag(self, tag, attrs):
                self.tags.append(tag)
                if tag == "img":
                    self.sources.append(dict(attrs)["src"])
        parser = Images()
        parser.feed(text)
        # per pair: before, after, diff; the first image of a pair is the last of the one before, so 3 + 3 images, 5 distinct files
        self.assertEqual(len(parser.sources), 6)
        for source in parser.sources:
            self.assertFalse(os.path.isabs(source) or "://" in source or source.startswith(".."), source)
            self.assertTrue(os.path.isfile(os.path.join(out, source)), source)
        self.assertNotIn("script", parser.tags)                              # self-contained: no <script>, no external address
        self.assertNotIn("http", text)
        for short in shorts:
            self.assertIn(short, text)
        # every image the folder holds is used
        pngs = {n for n in os.listdir(out) if n.endswith(".png")}
        self.assertEqual(pngs, set(parser.sources))

    def test_index_html_escapes_the_commit_subjects(self):
        subject = 'fix <b>"x"</b> & more'
        repo, shorts = self.repo(specs=["40 30 255 255 255"], subjects=[subject])
        run, out = self.andruck(repo, shorts)
        self.assertEqual(run.code, 0, run.out + run.err)
        with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("fix &lt;b&gt;&quot;x&quot;&lt;/b&gt; &amp; more", text)
        self.assertNotIn("<b>", text)

    def test_a_shared_folder_outside_the_checkout_is_refused_and_nothing_is_made_beside_it(self):
        repo, shorts = self.repo()
        os.makedirs(os.path.join(self.tmp, "sib"))                          # beside the repository: it exists, so the old check passed
        absolute = os.path.join(repo, "data", "prepared")
        for folder in ("../sib", "data/../../sib", absolute, ".", "data\\..\\..\\sib"):
            run, out = self.andruck(repo, shorts, "--share", folder)
            self.assertEqual(run.code, 1, folder)
            self.assertEqual(run.lines, [f"error: --share {folder} must stay inside the repository (no .., not absolute)"], folder)
            self.assertEqual(run.left_over(), [], folder)                   # nothing beside the checkout either
            self.assertFalse(os.path.exists(out), folder)                   # refused before the folder was made

    def test_an_image_path_outside_the_checkout_is_refused(self):
        repo, shorts = self.repo()
        outside = os.path.join(self.tmp, "fremd.png")
        with open(outside, "wb") as f:
            f.write(png_bytes(4, 4, lambda x, y: (1, 2, 3)))
        for flag, path in (("--png", "../../fremd.png"), ("--png", outside), ("--pdf", "../fremd.pdf")):
            run = Run(self, repo, "--commits", *shorts, "--build", "true", flag, path, "--out", os.path.join(self.tmp, "m"))
            self.assertEqual(run.code, 1, path)
            self.assertEqual(run.lines, [f"error: {flag} {path} must stay inside the repository (no .., not absolute)"])
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "m")))
            self.assertEqual(run.left_over(), [])

    @unittest.skipIf(sys.platform == "win32", "a link needs a privilege on Windows")
    def test_an_image_that_is_a_link_out_of_the_checkout_is_refused(self):
        repo, shorts = self.repo()
        secret = os.path.join(self.tmp, "geheim.png")
        with open(secret, "wb") as f:
            f.write(png_bytes(4, 4, lambda x, y: (1, 2, 3)))
        run, out = self.andruck(repo, shorts, build=f"mkdir -p export && ln -s {secret} export/map.png")
        self.assertEqual(run.code, 1, run.out)
        self.assertEqual(run.lines, [f"error: --png export/map.png leads outside the checkout"])
        self.assertEqual(run.left_over(), [])
        self.assertFalse([n for n in os.listdir(out) if n.endswith(".png")])        # nothing was copied in

    @unittest.skipIf(sys.platform == "win32", "a link needs a privilege on Windows")
    def test_a_commit_with_a_link_pointing_out_is_an_error_line(self):
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        os.symlink("/etc/passwd", os.path.join(repo, "leak"))
        git(repo, "add", "leak")
        git(repo, "commit", "-q", "-m", "a link out")
        run, _ = self.andruck(repo, ["HEAD"])
        self.assertEqual(run.code, 1, run.out)
        self.assertEqual(len(run.lines), 1, run.lines)
        self.assertTrue(run.lines[0].startswith(f"error: cannot unpack {git(repo, 'rev-parse', '--short', 'HEAD')}: "), run.lines)
        self.assertEqual(run.left_over(), [])

    @unittest.skipIf(sys.platform == "win32", "a link needs a privilege on Windows")
    def test_a_link_inside_the_tree_still_unpacks(self):
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        os.symlink("spec.txt", os.path.join(repo, "alias.txt"))
        git(repo, "add", "alias.txt")
        git(repo, "commit", "-q", "-m", "a link in")
        build = "python3 -c \"import os; assert os.readlink('alias.txt') == 'spec.txt'; exec(open('make.py').read())\""
        run, _ = self.andruck(repo, ["HEAD"], build=build)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertEqual(run.left_over(), [])

    def test_the_cleanup_leaves_the_shared_folder_as_it_was(self):                # final review minor 8: the link is removed, not followed
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        os.makedirs(os.path.join(repo, "data", "prepared", "roads"))
        with open(os.path.join(repo, "data", "prepared", "roads", "roads.gpkg"), "wb") as f:
            f.write(b"the user's data\n")
        def files() -> dict:
            found = {}
            for here, _, names in os.walk(os.path.join(repo, "data")):
                for name in names:
                    with open(os.path.join(here, name), "rb") as f:
                        found[os.path.relpath(os.path.join(here, name), repo)] = f.read()
            return found
        before = files()
        for build in ("python3 make.py", "python3 -c \"import sys; sys.exit(4)\""):      # a build that works, one that fails
            with self.subTest(build=build):
                run, _ = self.andruck(repo, shorts, build=build)
                self.assertEqual(run.code, 0 if build == "python3 make.py" else 1, run.out + run.err)
                self.assertEqual(run.left_over(), [])
                self.assertEqual(files(), before)

    def test_a_commit_that_holds_files_in_the_shared_folder_says_what_to_share(self):    # final review minor 2
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        with open(os.path.join(repo, "data", "README.md"), "w", encoding="utf-8") as f:
            f.write("where the data comes from\n")
        git(repo, "add", "data/README.md")
        git(repo, "commit", "-q", "-m", "data readme")
        out = os.path.join(self.tmp, "mappe")
        run = Run(self, repo, "--commits", "HEAD", "--build", "python3 make.py", "--png", "export/map.png", "--share", "data", "--out", out)
        self.assertEqual(run.code, 1, run.out + run.err)
        head = git(repo, "rev-parse", "--short", "HEAD")
        self.assertEqual(run.lines, [f"error: commit {head} holds files in data/, so it cannot be shared: give --share the folder "
                                     f"git ignores (data/prepared rather than data)"])
        self.assertNotIn("Errno", run.out)
        self.assertEqual(run.left_over(), [])
        self.assertTrue(os.path.isfile(os.path.join(repo, "data", "prepared", "marker.txt")))

    @unittest.skipIf(sys.platform == "win32", "the folder is copied on Windows")
    def test_the_shared_folder_is_a_link_in_the_checkout(self):
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        build = "python3 -c \"import os; assert os.path.islink('data/prepared'); exec(open('make.py').read())\""
        run, _ = self.andruck(repo, shorts, build=build)
        self.assertEqual(run.code, 0, run.out + run.err)

    def test_the_build_does_not_inherit_the_rerun_guard(self):
        """andruck runs itself again in QGIS's Python; a build that starts a kanevas script must not be told it is a second round."""
        repo, shorts = self.repo(specs=["40 30 255 255 255"])
        run, _ = self.andruck(repo, shorts, build="python3 -c \"import os,sys; sys.exit(7 if os.environ.get('KANEVAS_REEXEC') else 0)\"")
        self.assertEqual(run.code, 1)
        self.assertEqual(run.lines[0], f"error: the build of {shorts[0]} wrote no export/map.png")

    @unittest.skipUnless(PDFTOPPM, "pdftoppm not installed")
    def test_pdf_mode_rasterises_with_pdftoppm(self):
        repo, shorts = self.repo(specs=["x", "x"], script=MAKE_PDF)
        out = os.path.join(self.tmp, "mappe")
        run = Run(self, repo, "--commits", *shorts, "--build", "python3 make.py", "--pdf", "export/map.pdf", "--dpi", "100", "--out", out)
        self.assertEqual(run.code, 0, run.out + run.err)
        self.assertEqual(run.lines[0], f"built {shorts[0]} commit 0 (100x100)")
        with open(os.path.join(out, "report.json"), encoding="utf-8") as f:
            report = json.load(f)
        self.assertEqual(report["mode"], "pdf")
        self.assertEqual(report["pairs"][0]["changed"], 0)
        self.assertEqual(report["commits"][0]["size"], [100, 100])           # 72 pt at 100 dpi
        code, text, err = run_qgis("from qgis.PyQt.QtGui import QImage\nimg = QImage(sys.argv[1])\n"
                                   "print(img.pixelColor(10, 50).name(), img.pixelColor(90, 50).name())\n",
                                   os.path.join(out, report["commits"][0]["image"]))
        self.assertEqual((code, text.strip()), (0, "#ff0000 #ffffff"), err)   # the red half of the PDF, the white half
        self.assertEqual(run.left_over(), [])

    def test_pdf_without_pdftoppm_exits_3_and_names_png(self):
        repo, shorts = self.repo(specs=["x"], script=MAKE_PDF)
        with tempfile.TemporaryDirectory() as home:
            run = Run(self, repo, "--commits", *shorts, "--build", "python3 make.py", "--pdf", "export/map.pdf", "--out", os.path.join(self.tmp, "m"),
                      env={"PATH": "", "HOME": home, "USERPROFILE": home})
        self.assertEqual(run.code, 3, run.out)
        self.assertEqual(run.lines, ["andruck: --pdf needs pdftoppm (poppler), which is not installed; use --png with the PNG your build writes"])
        self.assertEqual(run.left_over(), [])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "m")))


class WithoutQgisTest(unittest.TestCase):
    def test_without_qgis_exits_3_and_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Run(self, tmp, "--commits", "HEAD", "--build", "true", "--png", "x.png", "--out", os.path.join(tmp, "m"),
                      env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(run.code, 3)
        self.assertEqual(run.lines, [qgis_run.missing_message()])


class ShareTest(unittest.TestCase):
    def test_a_folder_is_linked_and_on_windows_copied(self):
        import andruck
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "quelle", "prepared")
            os.makedirs(source)
            with open(os.path.join(source, "a.txt"), "w", encoding="utf-8") as f:
                f.write("a")
            linked = os.path.join(tmp, "a", "data", "prepared")
            copied = os.path.join(tmp, "b", "data", "prepared")
            andruck.share(source, linked, platform="linux")
            andruck.share(source, copied, platform="win32")
            self.assertTrue(os.path.islink(linked))
            self.assertEqual(os.path.realpath(linked), os.path.realpath(source))
            self.assertFalse(os.path.islink(copied))
            with open(os.path.join(copied, "a.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "a")

    def test_a_missing_source_is_an_error(self):
        import andruck
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                andruck.share(os.path.join(tmp, "fehlt"), os.path.join(tmp, "x", "y"))


if __name__ == "__main__":
    unittest.main()
