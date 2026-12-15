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
TOOLS = ("mutool", "gs", "pdffonts", "pdftoppm", "rsvg-convert", "npx", "build_pbf_glyphs")


def find(env=None, platform="linux", exists=lambda p: False, probe=lambda p: False, find_spec=lambda name: None):
    return qgis_run.find_qgis_python(env if env is not None else {}, platform, exists, glob.glob, probe=probe, find_spec=find_spec)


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

    def test_windows_without_env_names_the_variable(self):
        self.assertIsNone(find(platform="win32", exists=lambda p: True, probe=lambda p: True))
        self.assertIn("set KANEVAS_QGIS_PYTHON to QGIS's python-qgis.bat", qgis_run.missing_message("win32"))

    def test_no_qgis_variable_makes_every_step_say_no(self):
        env = {"KANEVAS_NO_QGIS": "1", "KANEVAS_QGIS_PYTHON": "/x/py"}
        self.assertIsNone(find(env, find_spec=lambda name: object(), exists=lambda p: True, probe=lambda p: True))
        self.assertFalse(qgis_run.qgis_available(env))

    def test_no_qgis_variable_zero_or_empty_is_off(self):
        for value in ("", "0"):
            self.assertEqual(find({"KANEVAS_NO_QGIS": value}, find_spec=lambda name: object()), [sys.executable])

    def test_qgis_available_follows_the_search(self):
        self.assertTrue(qgis_run.qgis_available({"KANEVAS_QGIS_PYTHON": "/x/py"}))


class ToolTest(unittest.TestCase):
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
                                      env={**os.environ, "PROFILE": folder})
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
