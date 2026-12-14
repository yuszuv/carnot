#!/usr/bin/env python3
"""Find QGIS's Python, start QGIS headless in a throwaway profile, and run a script with it.

Needs: Python 3. `env` and `start()` need PyQGIS (QGIS's own Python); finding it and `run` do not.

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

Which Python is QGIS's: $KANEVAS_QGIS_PYTHON; else the running one if it can import qgis; else, on Linux,
/usr/bin/python3 if that can. On Windows set KANEVAS_QGIS_PYTHON to QGIS's python-qgis.bat. KANEVAS_NO_QGIS=1 makes
all of this say "no QGIS" (the tests use it to try the path without QGIS).

The profile is the part that matters: standalone PyQGIS writes into the user's default QGIS profile, which this
never touches. QGIS 4 reads the profile folder from $QGIS_CUSTOM_CONFIG_PATH (the third argument of QgsApplication
is ignored), so start() sets that before anything imports qgis.core.

For a Ruby reader: a `with … as got:` block is `messages { |got| … }` (a context manager is a method that yields);
`Callable` is a lambda or method you can pass in (the parameters of find_qgis_python let a test fake the file system);
`sys.exit(n)` is `exit n`.
"""
import argparse
import atexit
import contextlib
import glob as globbing
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping

NO_QGIS_EXIT = 3
# Optional command-line tools (E5): a check that needs one skips itself with "not checked: <tool> missing".
# `npx fontnik` is the fallback for build_pbf_glyphs; npx is listed, not fontnik.
OPTIONAL_TOOLS = ("mutool", "gs", "pdffonts", "pdftoppm", "rsvg-convert", "npx", "build_pbf_glyphs")
CSS_GENERIC_FAMILIES = ("serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif",
                        "ui-monospace", "ui-rounded", "math", "emoji", "fangsong")


# ---------------------------------------------------------------- finding QGIS's Python

def no_qgis(env: Mapping = os.environ) -> bool:
    """True when KANEVAS_NO_QGIS asks to behave as if QGIS were not installed ("", "0" and unset are off). The one place that reads it."""
    return env.get("KANEVAS_NO_QGIS", "") not in ("", "0")


def can_import_qgis(python: str) -> bool:
    """Whether `python` (a path) can `import qgis.core`: asked of a fresh process, so nothing of it stays in this one."""
    try:
        return subprocess.run([python, "-c", "import qgis.core"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def find_qgis_python(env: Mapping = os.environ, platform: str = sys.platform, exists: Callable = os.path.exists,
                     glob: Callable = globbing.glob, probe: Callable = can_import_qgis,
                     find_spec: Callable = importlib.util.find_spec) -> list | None:
    """The command prefix that starts QGIS's Python (a list, ready for subprocess), or None when QGIS is not found.

    In this order: $KANEVAS_QGIS_PYTHON; the running Python when it can import qgis; on Linux /usr/bin/python3 when
    it can (the QGIS package of Debian, Ubuntu and Arch installs PyQGIS there). `exists`, `probe` and `find_spec` are
    parameters so a test can fake the machine; `glob` is part of the interface for a Windows search that is not
    written (the message says to set the variable)."""
    if no_qgis(env):
        return None
    if env.get("KANEVAS_QGIS_PYTHON"):
        return [env["KANEVAS_QGIS_PYTHON"]]
    if find_spec("qgis"):
        return [sys.executable]
    if platform.startswith("linux") and exists("/usr/bin/python3") and probe("/usr/bin/python3"):
        return ["/usr/bin/python3"]
    return None


def qgis_available(env: Mapping = os.environ) -> bool:
    """Whether QGIS's Python was found (and KANEVAS_NO_QGIS does not say otherwise)."""
    return find_qgis_python(env) is not None


def missing_message(platform: str = sys.platform) -> str:
    """What to do when QGIS's Python is not found."""
    if platform == "win32":
        return "QGIS not found: install QGIS and set KANEVAS_QGIS_PYTHON to QGIS's python-qgis.bat"
    return "QGIS not found: install QGIS (the package that brings PyQGIS) or set KANEVAS_QGIS_PYTHON to the Python that has it"


# ---------------------------------------------------------------- optional tools

def tool(name: str, platform: str = sys.platform, which: Callable = shutil.which) -> str | None:
    """The path of an optional command-line tool, or None: on PATH, else ~/.cargo/bin (where `cargo install` puts
    build_pbf_glyphs and that folder is often not on PATH). On Windows `gs` is also tried as gswin64c."""
    names = [name, "gswin64c"] if name == "gs" and platform == "win32" else [name]
    for candidate in names:
        found = which(candidate)
        if found:
            return found
    suffix = ".exe" if platform == "win32" else ""
    cargo = os.path.join(os.path.expanduser("~"), ".cargo", "bin", name + suffix)
    if os.path.isfile(cargo) and os.access(cargo, os.X_OK):
        return cargo
    return None


# ---------------------------------------------------------------- starting QGIS

_app = None


def start(profile_dir: str | None = None):
    """Start QGIS headless once per process and return the QgsApplication; a second call returns the same one.

    The profile is `profile_dir`, or a new temp folder that is removed at exit. $QT_QPA_PLATFORM defaults to
    offscreen. The prefix path is only set from $QGIS_PREFIX_PATH (a Python that finds QGIS does not need it)."""
    global _app
    if _app is not None:
        return _app
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if profile_dir is None:
        profile_dir = tempfile.mkdtemp(prefix="kanevas-profile-")
        atexit.register(shutil.rmtree, profile_dir, ignore_errors=True)    # runs after exitQgis (last in, first out)
    os.environ["QGIS_CUSTOM_CONFIG_PATH"] = profile_dir     # before qgis.core is imported: QGIS 4 ignores QgsApplication's profile argument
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


# ---------------------------------------------------------------- the commands

def font_families(T) -> list:
    """The fonts the design names: every non-generic family of every typography token's fontFamily, once, in order."""
    found = []
    for token in T.design("typography").values():
        value = token.get("$value")
        families = value.get("fontFamily") if isinstance(value, dict) else None
        for family in [families] if isinstance(families, str) else families if isinstance(families, list) else []:
            if isinstance(family, str) and family.lower() not in CSS_GENERIC_FAMILIES and family not in found:
                found.append(family)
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
        from qgis.core import Qgis
        from osgeo import gdal, ogr
    except ImportError as error:
        print(f"{missing_message()} ({error})")
        return NO_QGIS_EXIT
    print(f"python: {sys.executable} ({sys.version.split()[0]})")
    print(f"QGIS: {Qgis.version()}")
    print(f"GDAL: {gdal.VersionInfo('RELEASE_NAME')}")
    print(f"PMTiles driver: {'yes' if ogr.GetDriverByName('PMTiles') else 'no'}")
    for name in OPTIONAL_TOOLS:
        print(f"tool {name}: {tool(name) or 'missing'}")
    if T is not None:
        start()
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
