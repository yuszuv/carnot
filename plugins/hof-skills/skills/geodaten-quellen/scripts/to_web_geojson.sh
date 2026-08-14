#!/usr/bin/env bash
# to_web_geojson.sh — Vektorlayer als schlankes GeoJSON für Web/d3 exportieren.
#
# Bringt einen Layer nach EPSG:4326 (RFC 7946, ohne Z), generalisiert ihn für den
# Zielmaßstab, setzt die Koordinaten-Präzision und dünnt die Attribute aus.
# Optional wird derselbe Layer zusätzlich als GeoPackage abgelegt (fürs QGIS-Paket).
#
# Beachtet die -simplify-Einheiten-Falle: bei metrischem Quell-CRS wird die
# Toleranz VOR der Umprojektion in Metern angewandt, bei geographischem in Grad.
# Standard: 400 m bzw. ~0.004 Grad (Zielmaßstab ~1:2,5 Mio).
#
# Arch: sudo pacman -S gdal
#
# Beispiel (metrische Quelle, GPKG):
#   ./to_web_geojson.sh -i quelle.gpkg -l bahn -o bahn.geojson \
#      -s "name,rang,elektr" -t 400 --gpkg paket.gpkg
#
#   ./to_web_geojson.sh -i quelle.gpkg -l gewaesser -o gewaesser.geojson \
#      -s "name,rang" -t 400

set -euo pipefail

usage() {
  cat <<'EOF'
to_web_geojson.sh — Vektorlayer -> schlankes GeoJSON (4326, RFC7946) für Web/d3

Pflicht:
  -i INPUT      Quelle (GPKG/Shapefile/GeoJSON/…)
  -l LAYER      Layername in der Quelle
  -o OUTPUT     Ziel-GeoJSON

Optional:
  -s "F1,F2"    Attribute (kommagetrennt), die behalten werden (sonst alle)
  -t TOL        Generalisierungs-Toleranz. Zahl in QUELL-Einheiten:
                metrische Quelle -> Meter (z.B. 400), 4326-Quelle -> Grad (0.004).
                Default 400 (metrisch). 0 = nicht vereinfachen.
  -p PREC       Koordinaten-Nachkommastellen (Default 4)
  -d            "kein Z": Geometrie auf XY zwingen (-dim XY)
      --gpkg F  Zusätzlich denselben Layer als GeoPackage F ablegen (voll, im
                Original-CRS; für 3035 -g3035 setzen)
      --g3035   GPKG-Beigabe nach EPSG:3035 umprojizieren
  -h            Hilfe

Hinweise:
  * -simplify wird in QUELL-Einheiten angewandt (vor -t_srs). Toleranz passend
    zum Quell-CRS wählen (siehe -t).
  * Linien vorher per dissolve/merge auf ref/name zusammenfassen, sonst bleiben
    Knoten (siehe references/aufbereiten-export.md).
EOF
}

INPUT=""; LAYER=""; OUTPUT=""; SELECT=""; TOL="400"; PREC="4"
DIMXY=0; GPKG=""; G3035=0

# lange Optionen vorab herausfiltern
ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --gpkg) GPKG="$2"; shift 2 ;;
    --g3035) G3035=1; shift ;;
    *) ARGS+=("$1"); shift ;;
  esac
done
set -- "${ARGS[@]}"

while getopts "i:l:o:s:t:p:dh" opt; do
  case "$opt" in
    i) INPUT="$OPTARG" ;;
    l) LAYER="$OPTARG" ;;
    o) OUTPUT="$OPTARG" ;;
    s) SELECT="$OPTARG" ;;
    t) TOL="$OPTARG" ;;
    p) PREC="$OPTARG" ;;
    d) DIMXY=1 ;;
    h) usage; exit 0 ;;
    *) usage; exit 1 ;;
  esac
done

if [[ -z "$INPUT" || -z "$LAYER" || -z "$OUTPUT" ]]; then
  echo "Fehler: -i, -l und -o sind Pflicht." >&2; usage; exit 1
fi
command -v ogr2ogr >/dev/null 2>&1 || {
  echo "Fehler: ogr2ogr (GDAL) nicht gefunden. Arch: sudo pacman -S gdal" >&2; exit 1; }

# GeoJSON-Export aufbauen
GJ=(ogr2ogr -f GeoJSON -t_srs EPSG:4326
    -lco "COORDINATE_PRECISION=${PREC}" -lco RFC7946=YES)
[[ "$TOL" != "0" ]] && GJ+=(-simplify "$TOL")
[[ -n "$SELECT" ]] && GJ+=(-select "$SELECT")
[[ "$DIMXY" -eq 1 ]] && GJ+=(-dim XY)
GJ+=("$OUTPUT" "$INPUT" "$LAYER")

echo ">> GeoJSON: $LAYER -> $OUTPUT (4326, prec=$PREC, simplify=$TOL${SELECT:+, select=$SELECT})"
"${GJ[@]}"

if command -v stat >/dev/null 2>&1; then
  SZ=$(stat -c%s "$OUTPUT" 2>/dev/null || stat -f%z "$OUTPUT" 2>/dev/null || echo "?")
  echo ">> Größe: ${SZ} Bytes (Budget-Faustregel < 2 MB / Layer)"
fi

# Optional GPKG-Beigabe
if [[ -n "$GPKG" ]]; then
  GP=(ogr2ogr -f GPKG)
  [[ -f "$GPKG" ]] && GP+=(-update)
  [[ "$G3035" -eq 1 ]] && GP+=(-t_srs EPSG:3035)
  GP+=(-nln "$LAYER" "$GPKG" "$INPUT" "$LAYER")
  echo ">> GPKG: $LAYER -> $GPKG${G3035:+ (EPSG:3035)}"
  "${GP[@]}"
fi

echo ">> Fertig."
