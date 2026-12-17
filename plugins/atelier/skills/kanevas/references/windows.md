# Windows 11

**Untested.** The scripts read and write UTF-8 themselves and use no Linux-only path, but none has run on Windows yet.
The automatic search below is tested only with a faked file system on Linux.

1. Install QGIS 4 (the standalone installer, or OSGeo4W).
2. kanevas looks for QGIS's Python by itself: the batch file that starts it with PyQGIS. In this order, the first that
   can `import qgis.core` wins:

   1. `%KANEVAS_QGIS_PYTHON%`, if you set it (no check: it always wins).
   2. The Python that runs kanevas, when it has PyQGIS (for example in an OSGeo4W shell).
   3. `%OSGEO4W_ROOT%\bin\python-qgis.bat`, `C:\OSGeo4W\bin\python-qgis.bat`, `C:\OSGeo4W64\bin\python-qgis.bat`.
   4. The same three with `python-qgis-ltr.bat` (the LTR).
   5. `%ProgramFiles%\QGIS *\bin\python-qgis*.bat` of the standalone installer, the highest version first
      (`QGIS 4.10` before `QGIS 4.4`).

   If it finds nothing, or the wrong QGIS, point kanevas at the batch file yourself; that always has priority:

   ```powershell
   $env:KANEVAS_QGIS_PYTHON = "C:\OSGeo4W\bin\python-qgis.bat"            # OSGeo4W
   $env:KANEVAS_QGIS_PYTHON = "C:\Program Files\QGIS 4.4\bin\python-qgis.bat"  # the installer (its version in the path)
   ```

   For every session: *System Properties ▸ Environment Variables*, or `setx KANEVAS_QGIS_PYTHON "<path>"` once.
3. Check: `python "<skill>\scripts\qgis_run.py" env`. Exit 3 says QGIS was not found, where it looked and what to set.

`qgis_process` (QGIS's command-line tool, used for models) is the `qgis_process-qgis.bat` (`qgis_process-qgis-ltr.bat`
for the LTR) in the folder of the `python-qgis*.bat` that was found. It runs in a throwaway profile, never in your own.

Differences from Linux:

- `python` or `py` instead of `python3`.
- No `make`: run the command a Makefile target holds (`python build_project.py --stage 5 --tokens ..\design\tokens.json`;
  the Makefile shows each one, also for `make fetch`, `make prepare`, `make tutorial`, `make handover` and `make evidence`).
- `make fetch` and `make prepare` (`run_steps.py`): the shell text of a step is written to a temporary `.cmd` in the folder
  of `data-sources.yaml` and run with `cmd /c`, every line of it, so it has to be text that cmd understands, not bash. A
  model step runs the same on both systems: its parameters go to `qgis_process` as JSON, never through a shell.
- `make vendor` is a bash script: run it in Git Bash, or download the files by hand from the URLs in `vendor/fetch.sh`
  and compare each with the SHA-256 sum written beside it there.
- Ghostscript is `gswin64c`; `qgis_run.py` finds it. For `make evidence` it also finds Chrome
  (`%ProgramFiles%\Google\Chrome\Application\chrome.exe`) when no `chromium` is on `PATH`. `andruck.py --share` copies the
  folder instead of linking it.
