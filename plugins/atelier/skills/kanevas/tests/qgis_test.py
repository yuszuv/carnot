"""Helpers for the tests that need QGIS (not a test module itself: unittest discover skips it).

    from qgis_test import QGIS, QGIS_TIMEOUT, needs_qgis, run_qgis

    @needs_qgis
    def test_something(self):
        code, out, err = run_qgis("print('hi')")

Every QGIS test runs its QGIS work in a subprocess with QGIS's own Python (run_qgis), so no test inherits the
profile or the QgsApplication of another one. start_once() is for the rare test that needs a live QgsApplication in
the test process itself.

For a Ruby reader: a decorator is a function that takes a function and returns one, like a method wrapper;
`@needs_qgis` above a test is `test = needs_qgis(test)`.
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import qgis_run  # noqa: E402

QGIS = qgis_run.qgis_available()      # False without PyQGIS, and with KANEVAS_NO_QGIS=1
SKIP_REASON = "QGIS not installed"
needs_qgis = unittest.skipUnless(QGIS, SKIP_REASON)
QGIS_TIMEOUT = 300                    # s for a subprocess that starts QGIS: under load (a parallel run) a start takes more than a minute


def run_qgis(code: str, *args: str, env: dict | None = None, timeout: int = 120):
    """Run a Python snippet in QGIS's Python (a fresh process) → (exit code, stdout, stderr), both as text.

    The snippet sees the skill's scripts/ and tests/ folders on sys.path. `env` replaces the environment (default:
    the current one). PROJ_DEBUG=0 is set unless `env` says otherwise: PROJ would print "hgridshift: could not find required
    grid(s)" for every transformation that wants a grid this machine lacks, and the build does not use those."""
    prefix = qgis_run.find_qgis_python()
    if prefix is None:
        raise unittest.SkipTest(SKIP_REASON)
    setup = f"import sys; sys.path[:0] = [{SCRIPTS!r}, {HERE!r}]\n"
    env = {"PROJ_DEBUG": "0", **(os.environ if env is None else env)}
    result = subprocess.run([*prefix, "-c", setup + code, *args], capture_output=True, env=env, timeout=timeout)
    return result.returncode, result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace")


def start_once():
    """qgis_run.start() with a throwaway profile, once per process; skips the test when this interpreter has no PyQGIS."""
    import importlib.util
    if not QGIS or importlib.util.find_spec("qgis") is None:
        raise unittest.SkipTest(SKIP_REASON)
    return qgis_run.start()
