"""qgis_run.py: finding QGIS's Python, starting QGIS in a throwaway profile, the `env` and `run` commands, tool().

Run: python3 -m unittest tests.test_qgis_run -v   (from the skill folder)

The tests of find_qgis_python and tool() hand in fake `exists`, `probe`, `find_spec` and `which`, so they run the same
everywhere. The tests with @needs_qgis start QGIS in a subprocess (see qgis_test.py).

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; a lambda `lambda p: True` is
`->(p) { true }`; `mock.patch.dict(os.environ, …)` sets ENV keys for the length of the block.
"""
import glob
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import SCRIPTS, needs_qgis, run_qgis  # noqa: E402
import qgis_run  # noqa: E402

CLI = os.path.join(SCRIPTS, "qgis_run.py")
TOOLS = ("mutool", "gs", "pdffonts", "pdftoppm", "rsvg-convert", "npx", "build_pbf_glyphs", "chromium", "tippecanoe", "pdfunite")


def find(env=None, platform="linux", exists=lambda p: False, probe=lambda p: False, find_spec=lambda name: None, glob=glob.glob):
    return qgis_run.find_qgis_python(env if env is not None else {}, platform, exists, glob, probe=probe, find_spec=find_spec)


OSGEO = "C:\\OSGeo4W\\bin\\python-qgis.bat"
OSGEO64 = "C:\\OSGeo4W64\\bin\\python-qgis.bat"
OSGEO_LTR = "C:\\OSGeo4W\\bin\\python-qgis-ltr.bat"
INSTALLER = "C:\\Program Files\\QGIS {}\\bin\\python-qgis.bat"
INSTALLER_ENV = {"ProgramFiles": "C:\\Program Files"}


def windows(present, env=None, importable=None, **kwargs):
    """find() on a faked Windows where the files in `present` exist (the installer's are what glob finds) and the
    batch files in `importable` (default: all) can import qgis; also returns what was probed, in order."""
    probed = []
    found = find({**INSTALLER_ENV, **(env or {})}, platform="win32", exists=lambda p: p in present,
                 glob=lambda pattern: [p for p in present if p.startswith("C:\\Program Files\\QGIS ")],
                 probe=lambda p: probed.append(p) or importable is None or p in importable, **kwargs)
    return found, probed


def cli(*args, env=None):
    environment = dict(os.environ if env is None else env)
    return subprocess.run([sys.executable, CLI, *args], capture_output=True, env=environment)


def write_tokens(folder: str, families: list) -> str:
    """A tokens.json with one typography token per family (a list of families is one font stack)."""
    typography = {f"t{i}": {"$type": "typography", "$value": {"fontFamily": family, "fontWeight": 400}}
                  for i, family in enumerate(families)}
    path = os.path.join(folder, "tokens.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"typography": typography}, f, ensure_ascii=False)
    return path


class FindQgisPythonTest(unittest.TestCase):
    def test_env_variable_wins(self):
        env = {"KANEVAS_QGIS_PYTHON": "/x/py"}
        self.assertEqual(find(env, find_spec=lambda name: object(), exists=lambda p: True, probe=lambda p: True), ["/x/py"])

    def test_running_python_when_it_has_qgis(self):
        self.assertEqual(find(find_spec=lambda name: object()), [sys.executable])

    def test_linux_system_python_when_it_can_import_qgis(self):
        probed = []
        found = find(exists=lambda p: p == "/usr/bin/python3", probe=lambda p: probed.append(p) or True)
        self.assertEqual(found, ["/usr/bin/python3"])
        self.assertEqual(probed, ["/usr/bin/python3"])

    def test_the_probe_gives_a_qgis_under_load_time_to_start(self):        # final review flaky 2: a timeout would skip every QGIS test
        with mock.patch.object(qgis_run.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertTrue(qgis_run.can_import_qgis("/x/py"))
        self.assertGreaterEqual(run.call_args.kwargs["timeout"], 180)
        self.assertEqual(run.call_args.kwargs["timeout"], qgis_run.PROBE_TIMEOUT)

    def test_linux_system_python_without_qgis_is_not_taken(self):
        self.assertIsNone(find(exists=lambda p: True, probe=lambda p: False))
        self.assertIsNone(find(exists=lambda p: False, probe=lambda p: True))

    def test_none_without_qgis(self):
        self.assertIsNone(find())
        self.assertIn("KANEVAS_QGIS_PYTHON", qgis_run.missing_message("linux"))
        self.assertIn("install QGIS", qgis_run.missing_message("linux"))

    def test_windows_osgeo4w_root_first(self):
        mine = "D:\\OSGeo4W\\bin\\python-qgis.bat"
        found, probed = windows({OSGEO, OSGEO64, INSTALLER.format("4.4"), mine}, env={"OSGEO4W_ROOT": "D:\\OSGeo4W"})
        self.assertEqual((found, probed), ([mine], [mine]))
        self.assertEqual(windows({OSGEO64, OSGEO})[0], [OSGEO], "C:\\OSGeo4W before C:\\OSGeo4W64")
        self.assertEqual(windows({OSGEO64, INSTALLER.format("4.4")})[0], [OSGEO64], "OSGeo4W before the installer")

    def test_windows_after_the_variable_and_the_running_python(self):
        self.assertEqual(windows({OSGEO}, env={"KANEVAS_QGIS_PYTHON": "C:\\mine\\py.bat"}), ([ "C:\\mine\\py.bat"], []))
        self.assertEqual(windows({OSGEO}, find_spec=lambda name: object()), ([sys.executable], []))

    def test_windows_installer_highest_version(self):
        present = {INSTALLER.format(v) for v in ("4.4", "4.10", "3.40")}
        found, probed = windows(present)
        self.assertEqual((found, probed), ([INSTALLER.format("4.10")], [INSTALLER.format("4.10")]))
        self.assertEqual(windows(present, importable={INSTALLER.format("4.4")})[1],
                         [INSTALLER.format(v) for v in ("4.10", "4.4")], "next lower version when the highest fails")
        self.assertLess(qgis_run.qgis_version_key(INSTALLER.format("4.4")), qgis_run.qgis_version_key(INSTALLER.format("4.10")))
        self.assertLess(qgis_run.qgis_version_key(INSTALLER.format("3.40")), qgis_run.qgis_version_key(INSTALLER.format("4.4")))

    def test_windows_ltr_after_regular(self):
        found, probed = windows({OSGEO_LTR, OSGEO64, INSTALLER.format("4.4")})
        self.assertEqual((found, probed), ([OSGEO64], [OSGEO64]), "a regular OSGeo4W64 before an ltr in OSGeo4W")
        found, probed = windows({OSGEO_LTR, INSTALLER.format("4.4")})
        self.assertEqual((found, probed), ([OSGEO_LTR], [OSGEO_LTR]), "ltr before the installer")
        ltr_in_installer = "C:\\Program Files\\QGIS 4.4\\bin\\python-qgis-ltr.bat"
        self.assertEqual(windows({ltr_in_installer, INSTALLER.format("4.4")})[1][0], INSTALLER.format("4.4"))

    def test_windows_probe_failure_skips_candidate(self):
        found, probed = windows({OSGEO, OSGEO64, INSTALLER.format("4.4")}, importable={OSGEO64})
        self.assertEqual((found, probed), ([OSGEO64], [OSGEO, OSGEO64]))
        self.assertEqual(windows({OSGEO}, importable=set()), (None, [OSGEO]))

    def test_windows_does_not_probe_the_same_file_twice(self):
        self.assertEqual(windows({OSGEO}, env={"OSGEO4W_ROOT": "C:\\OSGeo4W"}, importable=set()), (None, [OSGEO]))

    def test_windows_nothing_found_message_names_variable(self):
        self.assertEqual(windows(set()), (None, []))
        message = qgis_run.missing_message("win32")
        self.assertIn("set KANEVAS_QGIS_PYTHON to QGIS's python-qgis.bat", message)
        for place in ("OSGEO4W_ROOT", "C:\\OSGeo4W", "QGIS *"):
            self.assertIn(place, message)

    def test_windows_search_is_only_for_windows(self):
        self.assertIsNone(find(platform="linux", exists=lambda p: True, glob=lambda pattern: [INSTALLER.format("4.4")],
                               probe=lambda p: p != "/usr/bin/python3", env=INSTALLER_ENV))

    def test_no_qgis_variable_makes_every_step_say_no(self):
        env = {"KANEVAS_NO_QGIS": "1", "KANEVAS_QGIS_PYTHON": "/x/py"}
        self.assertIsNone(find(env, find_spec=lambda name: object(), exists=lambda p: True, probe=lambda p: True))
        self.assertFalse(qgis_run.qgis_available(env))

    def test_no_qgis_variable_zero_or_empty_is_off(self):
        for value in ("", "0"):
            self.assertEqual(find({"KANEVAS_NO_QGIS": value}, find_spec=lambda name: object()), [sys.executable])

    def test_qgis_available_follows_the_search(self):
        self.assertTrue(qgis_run.qgis_available({"KANEVAS_QGIS_PYTHON": "/x/py"}))


class QgisProcessCommandTest(unittest.TestCase):
    def test_qgis_process_command_linux(self):
        self.assertEqual(qgis_run.qgis_process_command({}, "linux", which=lambda name: "/usr/bin/" + name), ["/usr/bin/qgis_process"])
        self.assertIsNone(qgis_run.qgis_process_command({}, "linux", which=lambda name: None))

    def test_windows_takes_the_batch_file_next_to_python_qgis(self):
        for python, process in ((OSGEO, "C:\\OSGeo4W\\bin\\qgis_process-qgis.bat"),
                                (OSGEO_LTR, "C:\\OSGeo4W\\bin\\qgis_process-qgis-ltr.bat"),
                                (INSTALLER.format("4.4"), "C:\\Program Files\\QGIS 4.4\\bin\\qgis_process-qgis.bat")):
            command = qgis_run.qgis_process_command({"KANEVAS_QGIS_PYTHON": python}, "win32", which=lambda name: None,
                                                    exists=lambda p: p == process)
            self.assertEqual(command, [process])

    def test_windows_falls_back_to_path_and_then_to_none(self):
        env = {"KANEVAS_QGIS_PYTHON": OSGEO}
        self.assertEqual(qgis_run.qgis_process_command(env, "win32", which=lambda name: "C:\\x\\" + name + ".bat",
                                                       exists=lambda p: False), ["C:\\x\\qgis_process.bat"])
        self.assertIsNone(qgis_run.qgis_process_command(env, "win32", which=lambda name: None, exists=lambda p: False))

    def test_none_when_qgis_is_switched_off(self):
        self.assertIsNone(qgis_run.qgis_process_command({"KANEVAS_NO_QGIS": "1"}, "linux", which=lambda name: "/usr/bin/qgis_process"))


class DisposableEnvTest(unittest.TestCase):
    def test_a_new_profile_folder_each_time_and_the_users_is_overridden(self):
        users = {"QGIS_CUSTOM_CONFIG_PATH": "/home/me/.local/share/QGIS", "HOME": "/home/me"}
        with mock.patch.dict(os.environ, users):
            first, second = qgis_run.disposable_env(), qgis_run.disposable_env()
            self.assertEqual(os.environ["QGIS_CUSTOM_CONFIG_PATH"], users["QGIS_CUSTOM_CONFIG_PATH"], "this process is left alone")
        for profile in (first["QGIS_CUSTOM_CONFIG_PATH"], second["QGIS_CUSTOM_CONFIG_PATH"]):
            self.addCleanup(shutil.rmtree, profile, True)
            self.assertTrue(os.path.basename(profile).startswith("kanevas-profile-"), profile)
            self.assertTrue(os.path.isdir(profile))
        self.assertNotEqual(first["QGIS_CUSTOM_CONFIG_PATH"], second["QGIS_CUSTOM_CONFIG_PATH"])
        self.assertEqual((first["HOME"], first["QT_QPA_PLATFORM"]), ("/home/me", "offscreen"))

    def test_platform_of_the_caller_stays_and_a_given_profile_is_used(self):
        with mock.patch.dict(os.environ, {"QT_QPA_PLATFORM": "xcb"}), tempfile.TemporaryDirectory() as folder:
            env = qgis_run.disposable_env(folder)
        self.assertEqual((env["QT_QPA_PLATFORM"], env["QGIS_CUSTOM_CONFIG_PATH"]), ("xcb", folder))


class OwnedTempTest(unittest.TestCase):
    """What a run leaves in the temp folder: nothing. The profile and every temp folder Qt makes (qt_temp-*) lie in one folder
    that is removed when the process ends, also when a signal ends it."""
    def test_the_temp_folder_of_a_run_lies_in_its_profile(self):
        with tempfile.TemporaryDirectory() as callers, mock.patch.dict(os.environ, {"TMPDIR": callers}):
            env = qgis_run.disposable_env()
            self.addCleanup(shutil.rmtree, env["QGIS_CUSTOM_CONFIG_PATH"], True)
            temp = os.path.join(env["QGIS_CUSTOM_CONFIG_PATH"], "tmp")
            self.assertTrue(os.path.isdir(temp))
            for name in ("TMPDIR", "TMP", "TEMP"):                  # POSIX and Windows
                self.assertEqual(env[name], temp, name)
            self.assertEqual(os.environ["TMPDIR"], callers, "this process is left alone")

    def test_a_given_profile_keeps_the_temp_folder_of_the_caller(self):
        with mock.patch.dict(os.environ, {"TMPDIR": "/somewhere/else"}), tempfile.TemporaryDirectory() as folder:
            env = qgis_run.disposable_env(folder)
            self.assertEqual(os.listdir(folder), [])
        self.assertEqual(env["TMPDIR"], "/somewhere/else")

    @unittest.skipIf(sys.platform == "win32", "SIGTERM ends a Windows process without letting it clean up")
    def test_a_signal_that_ends_the_run_removes_the_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            code = ("import os, sys, time, qgis_run\n"
                    "print(qgis_run.disposable_env()['QGIS_CUSTOM_CONFIG_PATH'], flush=True)\n"
                    "time.sleep(60)\n")
            child = subprocess.Popen([sys.executable, "-c", code], cwd=SCRIPTS, stdout=subprocess.PIPE, text=True,
                                     env={**os.environ, "TMPDIR": folder})
            self.addCleanup(child.stdout.close)
            self.addCleanup(child.kill)
            profile = child.stdout.readline().strip()
            self.assertTrue(os.path.isdir(profile), profile)
            child.send_signal(signal.SIGTERM)
            child.wait(timeout=30)
            self.assertEqual(os.listdir(folder), [])
            self.assertEqual(child.returncode, -signal.SIGTERM, "the parent sees the signal, not an exit code")

    @unittest.skipIf(sys.platform == "win32", "SIGTERM ends a Windows process without letting it clean up")
    def test_code_that_catches_system_exit_cannot_hold_back_the_signal(self):
        with tempfile.TemporaryDirectory() as folder:
            code = ("import qgis_run, time\n"
                    "qgis_run.disposable_env()\n"
                    "print('ready', flush=True)\n"
                    "try:\n"
                    "    time.sleep(60)\n"
                    "except SystemExit:\n"
                    "    print('swallowed', flush=True)\n"
                    "    time.sleep(60)\n"
                    "except:\n"
                    "    time.sleep(60)\n")
            child = subprocess.Popen([sys.executable, "-c", code], cwd=SCRIPTS, stdout=subprocess.PIPE, text=True,
                                     env={**os.environ, "TMPDIR": folder})
            self.addCleanup(child.stdout.close)
            self.addCleanup(child.kill)
            self.assertEqual(child.stdout.readline().strip(), "ready")
            child.send_signal(signal.SIGTERM)
            child.wait(timeout=30)
            self.assertEqual((child.returncode, child.stdout.read()), (-signal.SIGTERM, ""))
            self.assertEqual(os.listdir(folder), [])

    @needs_qgis
    def test_a_qgis_run_leaves_nothing_in_the_temp_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = run_qgis("import qgis_run\nqgis_run.start()\nfrom qgis.core import QgsRectangle\nprint(QgsRectangle(0, 0, 1, 1).area())\n",
                                      env={**os.environ, "TMPDIR": folder})
            self.assertEqual((code, out.strip()), (0, "1.0"), err)
            self.assertEqual(os.listdir(folder), [])              # not the profile, not the qt_temp-* folders QGIS makes

    @needs_qgis
    def test_qgis_in_the_run_makes_its_temp_folders_inside_the_profile(self):
        code, out, err = run_qgis("import os, qgis_run\nqgis_run.start()\nprint(os.environ['TMPDIR'], os.environ['QGIS_CUSTOM_CONFIG_PATH'])\n")
        self.assertEqual(code, 0, err)
        temp, profile = out.split()
        self.assertEqual(temp, os.path.join(profile, "tmp"))


class ToolTest(unittest.TestCase):
    def test_tool_chromium_aliases(self):
        asked = []
        found = qgis_run.tool("chromium", which=lambda name: asked.append(name) or (name if name == "google-chrome" else None))
        self.assertEqual((found, asked), ("google-chrome", ["chromium", "chromium-browser", "google-chrome"]))
        asked.clear()
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            self.assertIsNone(qgis_run.tool("chromium", which=lambda name: asked.append(name)))
        self.assertEqual(asked, ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"])

    def test_tool_chromium_on_windows_also_looks_for_chrome_exe(self):
        chrome = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
        found = qgis_run.tool("chromium", platform="win32", which=lambda name: None, env=INSTALLER_ENV, isfile=lambda p: p == chrome)
        self.assertEqual(found, chrome)
        self.assertIsNone(qgis_run.tool("chromium", platform="linux", which=lambda name: None, env=INSTALLER_ENV,
                                        isfile=lambda p: p == chrome))

    def test_the_new_optional_tools_are_listed(self):
        for name in ("chromium", "tippecanoe", "pdfunite"):
            self.assertIn(name, qgis_run.OPTIONAL_TOOLS)

    def test_on_path(self):
        self.assertEqual(qgis_run.tool("x", which=lambda name: "/bin/x"), "/bin/x")

    def test_cargo_bin_when_not_on_path(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, ".cargo", "bin"))
            path = os.path.join(home, ".cargo", "bin", "build_pbf_glyphs")
            with open(path, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n")
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
                self.assertIsNone(qgis_run.tool("build_pbf_glyphs", which=lambda name: None))   # not executable yet
                os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
                self.assertEqual(qgis_run.tool("build_pbf_glyphs", which=lambda name: None), path)
                self.assertIsNone(qgis_run.tool("not_there", which=lambda name: None))

    def test_ghostscript_on_windows_is_gswin64c(self):
        asked = []
        found = qgis_run.tool("gs", platform="win32", which=lambda name: asked.append(name) or (name if name == "gswin64c" else None))
        self.assertEqual((found, asked), ("gswin64c", ["gs", "gswin64c"]))

    def test_nothing_found(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            self.assertIsNone(qgis_run.tool("gs", which=lambda name: None))


def tiny_pdf(path: str, sizes: list) -> str:
    """A PDF of one empty page per (width, height) in pt of `sizes`, written by hand (objects, xref, trailer) → `path`."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (3 + i) for i in range(len(sizes))) + b"] /Count %d >>" % len(sizes)]
    objects += [b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] >>" % size for size in sizes]
    data, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    data += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    with open(path, "wb") as f:
        f.write(data)
    return path


class UnitePdfsTest(unittest.TestCase):
    """qgis_run.unite_pdfs: the PDFs of an atlas (overview, sheets, register) as one, through pdfunite when it is there."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-unite-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.parts = [tiny_pdf(os.path.join(self.tmp, f"{name}.pdf"), sizes)
                      for name, sizes in (("overview", [(300, 200)]), ("sheets", [(301, 200), (302, 200)]), ("index", [(303, 200)]))]
        self.out = os.path.join(self.tmp, "all.pdf")

    @unittest.skipUnless(qgis_run.tool("pdfunite"), "pdfunite not installed")
    def test_the_parts_are_joined_in_their_order(self):
        self.assertTrue(qgis_run.unite_pdfs(self.parts, self.out))
        self.assertEqual(qgis_run.pdf_page_sizes(self.out), [(300, 200), (301, 200), (302, 200), (303, 200)])
        self.assertEqual(sorted(os.listdir(self.tmp)), ["all.pdf", "index.pdf", "overview.pdf", "sheets.pdf"])     # no temporary file left

    def test_without_pdfunite_nothing_is_written(self):
        with mock.patch.object(qgis_run, "tool", lambda name: None):
            self.assertFalse(qgis_run.unite_pdfs(self.parts, self.out))
        self.assertFalse(os.path.exists(self.out))

    def test_a_failing_pdfunite_is_an_error_and_leaves_no_file(self):
        fake = os.path.join(self.tmp, "pdfunite")
        with open(fake, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho 'Syntax Error: Could not merge damaged documents' >&2\nexit 1\n")
        os.chmod(fake, 0o755)
        with mock.patch.object(qgis_run, "tool", lambda name: fake if name == "pdfunite" else None):
            with self.assertRaises(RuntimeError) as raised:
                qgis_run.unite_pdfs(self.parts, self.out)
        self.assertEqual(str(raised.exception), "pdfunite: Syntax Error: Could not merge damaged documents")
        self.assertEqual(sorted(os.listdir(self.tmp)), ["index.pdf", "overview.pdf", "pdfunite", "sheets.pdf"])


class RerunWithQgisTest(unittest.TestCase):
    """qgis_run.rerun_with_qgis: the one re-start of a script with QGIS's Python (testsheet, check_symbols), with fakes for what it asks."""

    def rerun(self, argv=("a", "--b"), *, spec=None, no_qgis=False, prefix=("/opt/qgis/python3",), env=None, code=0):
        calls = []
        with mock.patch.object(qgis_run.importlib.util, "find_spec", return_value=spec), \
                mock.patch.object(qgis_run, "no_qgis", return_value=no_qgis), \
                mock.patch.object(qgis_run, "find_qgis_python", return_value=list(prefix) if prefix else None), \
                mock.patch.dict(os.environ, env or {}, clear=False), \
                mock.patch.object(qgis_run.subprocess, "call", side_effect=lambda command, env: calls.append((command, env.get(qgis_run.REEXEC))) or code):
            os.environ.pop(qgis_run.REEXEC, None) if env is None else None
            with mock.patch("builtins.print") as shown:
                result = qgis_run.rerun_with_qgis("/skill/scripts/tool.py", list(argv))
        return result, calls, [call.args[0] for call in shown.call_args_list]

    def test_none_when_this_python_has_qgis(self):
        self.assertEqual(self.rerun(spec=object()), (None, [], []))

    def test_runs_the_script_again_with_qgis_python_and_tells_the_child(self):
        result, calls, shown = self.rerun(code=7)
        self.assertEqual((result, calls, shown), (7, [(["/opt/qgis/python3", "/skill/scripts/tool.py", "a", "--b"], "1")], []))

    def test_the_guard_ends_a_second_round_with_the_missing_message(self):
        result, calls, shown = self.rerun(env={qgis_run.REEXEC: "1"})
        self.assertEqual((result, calls, shown), (qgis_run.NO_QGIS_EXIT, [], [qgis_run.missing_message()]))

    def test_no_qgis_found_or_switched_off_says_so(self):
        for kwargs in ({"prefix": None}, {"no_qgis": True, "spec": object(), "prefix": None}):      # KANEVAS_NO_QGIS also makes the search find nothing
            result, calls, shown = self.rerun(**kwargs)
            self.assertEqual((result, calls, shown), (qgis_run.NO_QGIS_EXIT, [], [qgis_run.missing_message()]), kwargs)

    def test_the_scripts_share_the_one_definition(self):
        import build_assets
        import check_symbols
        import testsheet
        self.assertEqual(build_assets.REEXEC, qgis_run.REEXEC)
        self.assertFalse(hasattr(testsheet, "rerun_with_qgis") or hasattr(check_symbols, "rerun_with_qgis"))


class WithoutQgisTest(unittest.TestCase):
    ENV = {**os.environ, "KANEVAS_NO_QGIS": "1"}

    def test_env_exits_3_and_says_what_to_do(self):
        result = cli("env", env=self.ENV)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn(b"KANEVAS_QGIS_PYTHON", result.stdout + result.stderr)

    def test_run_exits_3(self):
        self.assertEqual(cli("run", "whatever.py", env=self.ENV).returncode, 3)


@needs_qgis
class QgisRunTest(unittest.TestCase):
    def test_profile_is_throwaway(self):
        code, out, err = run_qgis(
            "import os, qgis_run\n"
            "qgis_run.start()\n"
            "from qgis.core import QgsApplication\n"
            "print(os.path.realpath(QgsApplication.qgisSettingsDirPath()))\n"
            "print(os.path.realpath(os.environ['QGIS_CUSTOM_CONFIG_PATH']))\n")
        self.assertEqual(code, 0, err)
        settings, profile = out.split()
        self.assertTrue(os.path.basename(profile).startswith("kanevas-profile-"), profile)
        self.assertTrue(settings.startswith(profile), (settings, profile))
        self.assertTrue(profile.startswith(os.path.realpath(tempfile.gettempdir())), profile)
        self.assertFalse(os.path.exists(profile), "the throwaway profile is removed when the process ends")

    def test_given_profile_dir_is_used_and_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = run_qgis("import qgis_run, os\nqgis_run.start(os.environ['PROFILE'])\n"
                                      "from qgis.core import QgsApplication\nprint(QgsApplication.qgisSettingsDirPath())\n",
                                      env={**os.environ, "PROFILE": folder, "TMPDIR": folder})        # Qt's qt_temp-* go where the caller says
            self.assertEqual(code, 0, err)
            self.assertTrue(os.path.realpath(out.strip()).startswith(os.path.realpath(folder)), out)
            self.assertTrue(os.path.isdir(folder))

    def test_start_is_idempotent_and_offscreen(self):
        code, out, err = run_qgis(
            "import os, qgis_run\n"
            "a = qgis_run.start(); b = qgis_run.start()\n"
            "print(a is b, os.environ['QT_QPA_PLATFORM'])\n",
            env={k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"})
        self.assertEqual((code, out.strip()), (0, "True offscreen"), err)

    def test_messages_collects_warnings_and_worse(self):
        code, out, err = run_qgis(
            "import qgis_run\n"
            "qgis_run.start()\n"
            "from qgis.core import Qgis, QgsMessageLog\n"
            "with qgis_run.messages() as got:\n"
            "    QgsMessageLog.logMessage('just info', 'kanevas', Qgis.MessageLevel.Info)\n"
            "    QgsMessageLog.logMessage('careful', 'kanevas', Qgis.MessageLevel.Warning)\n"
            "    QgsMessageLog.logMessage('broken', 'kanevas', Qgis.MessageLevel.Critical)\n"
            "print(got)\n")
        self.assertEqual(code, 0, err)
        self.assertIn("careful", out)
        self.assertIn("broken", out)
        self.assertNotIn("just info", out)

    def test_start_once_is_the_same_app_each_time(self):
        code, out, err = run_qgis("import qgis_test\nprint(qgis_test.start_once() is qgis_test.start_once())\n")
        self.assertEqual((code, out.strip()), (0, "True"), err)

    def test_env_reports_versions_pmtiles_and_every_tool(self):
        result = cli("env")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.decode("utf-8").splitlines()
        for start in ("python: ", "QGIS: ", "GDAL: "):
            self.assertTrue(any(line.startswith(start) for line in lines), (start, lines))
        self.assertTrue(any(line in ("PMTiles driver: yes", "PMTiles driver: no") for line in lines), lines)
        for name in TOOLS:
            self.assertTrue(any(line.startswith(f"tool {name}: ") for line in lines), (name, lines))
        self.assertFalse([line for line in lines if line.startswith("missing font")], "no --tokens, no font check")

    def test_the_pmtiles_driver_is_answered_and_the_missing_message_names_gdal(self):
        self.assertIsInstance(qgis_run.pmtiles_driver(), bool)
        self.assertTrue(qgis_run.PMTILES_MISSING.startswith("PMTiles driver missing: GDAL 3.8 or newer"))
        self.assertTrue(qgis_run.PMTILES_MISSING.isascii(), "printed on a Windows console as it is")
        result = cli("env")
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertEqual(f"  {qgis_run.PMTILES_MISSING}" in lines, "PMTiles driver: no" in lines, "the message follows the line when the driver is missing")

    def test_env_reports_missing_font(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_tokens(folder, [["Nofont Sans", "sans-serif"], "Nofont Serif"])
            result = cli("env", "--tokens", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertIn("missing font: Nofont Sans", lines)
        self.assertIn("missing font: Nofont Serif", lines)
        self.assertNotIn("missing font: sans-serif", lines)       # a CSS generic is not a font to install

    def test_env_with_unreadable_tokens_says_so(self):
        result = cli("env", "--tokens", os.path.join(tempfile.gettempdir(), "kanevas-no-such-tokens.json"))
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"cannot read", result.stdout + result.stderr)

    def test_run_passes_the_exit_code_and_arguments_on(self):
        with tempfile.TemporaryDirectory() as folder:
            script = os.path.join(folder, "probe.py")
            with open(script, "w", encoding="utf-8") as f:
                f.write("import sys\nprint(sys.argv[1:])\nsys.exit(7)\n")
            result = cli("run", script, "a", "--b")
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stdout.decode("utf-8").strip(), "['a', '--b']")


if __name__ == "__main__":
    unittest.main()
