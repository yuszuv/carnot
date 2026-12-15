#!/usr/bin/env bash
# Puts the run folder together: the mini fixture of the skill's tests (one source, no copy to drift), the GeoPackage
# written by make_fixture.py (*.gpkg is not in git), and a file of hand work the build must leave alone.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
skill="$here/../.."
mini="$skill/tests/fixtures/mini"
py=python3
[ -x /usr/bin/python3 ] && py=/usr/bin/python3        # the Python that has GDAL (QGIS's)

cp -R "$mini/tokens.json" "$mini/symbols" "$mini/data-sources.yaml" .
"$py" "$skill/tests/make_fixture.py" . >/dev/null
"$py" - <<'PY'
import zipfile
with zipfile.ZipFile("meine-karte.qgz", "w") as z:
    z.writestr("meine-karte.qgs", "<!-- hand work of the user: legend moved by hand, do not overwrite -->\n<qgis/>\n")
PY
