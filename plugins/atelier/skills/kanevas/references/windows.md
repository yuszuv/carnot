# Windows 11

**Untested.** The scripts read and write UTF-8 themselves and use no Linux-only path, but none has run on Windows yet.
An automatic search for QGIS's Python on Windows comes in 0.11.

1. Install QGIS 4 (the standalone installer, or OSGeo4W).
2. Point kanevas at QGIS's Python: the batch file that starts it with PyQGIS.

   ```powershell
   $env:KANEVAS_QGIS_PYTHON = "C:\OSGeo4W\bin\python-qgis.bat"            # OSGeo4W
   $env:KANEVAS_QGIS_PYTHON = "C:\Program Files\QGIS 4.4\bin\python-qgis.bat"  # the installer (its version in the path)
   ```

   For every session: *System Properties ▸ Environment Variables*, or `setx KANEVAS_QGIS_PYTHON "<path>"` once.
3. Check: `python "<skill>\scripts\qgis_run.py" env`. Exit 3 says QGIS was not found and what to set.

Differences from Linux:

- `python` or `py` instead of `python3`.
- No `make`: run the command a Makefile target holds (`python build_project.py --stage 5 --tokens ..\design\tokens.json`;
  the Makefile shows each one).
- `make vendor` is a bash script: run it in Git Bash, or download the files by hand from the URLs in `vendor/fetch.sh`
  and compare each with the SHA-256 sum written beside it there.
- Ghostscript is `gswin64c`; `qgis_run.py` finds it. `andruck.py --share` copies the folder instead of linking it.
