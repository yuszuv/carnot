#!/usr/bin/env bash
# wfs_to_gpkg.sh — WFS/OAPIF-FeatureType als GeoPackage-Snapshot ziehen,
# optional auf Bounding-Box clippen und ins Ziel-CRS umprojizieren.
#
# Der robuste Standardweg, um Online-Vektordaten offline- und QField-tauglich zu
# machen. Setzt GDAL/ogr2ogr voraus (in QGIS-Umgebungen vorhanden).
#
# Arch Linux: gdal ist im offiziellen Repo -> `sudo pacman -S gdal`
#
# Beispiele:
#   # BfN-Schutzgebiete (FFH) für einen BBox-Ausschnitt in 25833:
#   ./wfs_to_gpkg.sh \
#     -u "https://geodienste.bfn.de/ogc/wfs/schutzgebiet" \
#     -t "Fauna_Flora_Habitat_Gebiete" \
#     -o schutzgebiete.gpkg -n ffh \
#     -b "410000 5790000 430000 5810000" -s EPSG:25833
#
#   # Brandenburg-Schutzgebiete (NSG), ganze Ebene ohne Clip:
#   ./wfs_to_gpkg.sh \
#     -u "https://inspire.brandenburg.de/services/schutzg_wfs" \
#     -t "app:nsg" -o bb_nsg.gpkg -n nsg

set -euo pipefail

usage() {
  cat <<'EOF'
wfs_to_gpkg.sh — WFS/OAPIF -> GeoPackage (optional Clip + Reprojektion)

Pflicht:
  -u URL        Basis-URL des WFS (ohne ?REQUEST=... Query)
  -t TYPENAME   FeatureType/Layername des WFS (z.B. app:nsg)
  -o OUTPUT     Ziel-GeoPackage (.gpkg). Existiert es, wird der Layer ergaenzt.

Optional:
  -n NAME       Layername in der GPKG (Default: aus TYPENAME abgeleitet)
  -b "BBOX"     Bounding-Box "xmin ymin xmax ymax" im Ziel-CRS (Clip)
  -s SRS        Ziel-CRS als EPSG:xxxx (Default: unveraendert lassen)
  -v VERSION    WFS-Version (Default: 2.0.0)
  -h            Diese Hilfe

Hinweise:
  * BBOX-Werte im -s Ziel-CRS angeben (Brandenburg 25833, RLP 25832).
  * Bei deutschen Altdiensten Encoding pruefen; ogr2ogr uebernimmt es i.d.R.
    aus dem GML-Header. Bei Umlaut-Muell nachtraeglich in QGIS Encoding setzen.
EOF
}

NAME=""; BBOX=""; SRS=""; VERSION="2.0.0"
URL=""; TYPENAME=""; OUTPUT=""

while getopts "u:t:o:n:b:s:v:h" opt; do
  case "$opt" in
    u) URL="$OPTARG" ;;
    t) TYPENAME="$OPTARG" ;;
    o) OUTPUT="$OPTARG" ;;
    n) NAME="$OPTARG" ;;
    b) BBOX="$OPTARG" ;;
    s) SRS="$OPTARG" ;;
    v) VERSION="$OPTARG" ;;
    h) usage; exit 0 ;;
    *) usage; exit 1 ;;
  esac
done

if [[ -z "$URL" || -z "$TYPENAME" || -z "$OUTPUT" ]]; then
  echo "Fehler: -u, -t und -o sind Pflicht." >&2
  usage; exit 1
fi

command -v ogr2ogr >/dev/null 2>&1 || {
  echo "Fehler: ogr2ogr (GDAL) nicht gefunden. Arch: sudo pacman -S gdal" >&2
  exit 1
}

# Layername ableiten, falls nicht gesetzt (Namespace-Praefix entfernen)
if [[ -z "$NAME" ]]; then
  NAME="${TYPENAME##*:}"
fi

SRC="WFS:${URL}?VERSION=${VERSION}"

# Argumentliste aufbauen
ARGS=(-f GPKG)
# an bestehende GPKG anhaengen statt ueberschreiben
if [[ -f "$OUTPUT" ]]; then
  ARGS+=(-update)
fi
ARGS+=(-nln "$NAME")
[[ -n "$SRS"  ]] && ARGS+=(-t_srs "$SRS")
if [[ -n "$BBOX" ]]; then
  # shellcheck disable=SC2206
  B=($BBOX)
  if [[ ${#B[@]} -ne 4 ]]; then
    echo "Fehler: -b braucht genau 4 Werte: \"xmin ymin xmax ymax\"" >&2
    exit 1
  fi
  ARGS+=(-spat "${B[0]}" "${B[1]}" "${B[2]}" "${B[3]}")
  # -spat_srs = Ziel-CRS, falls angegeben, sonst wird -spat im Quell-CRS erwartet
  [[ -n "$SRS" ]] && ARGS+=(-spat_srs "$SRS")
fi

echo ">> Ziehe '$TYPENAME' von $URL"
echo ">> Ziel: $OUTPUT (Layer '$NAME')${SRS:+, CRS $SRS}${BBOX:+, Clip [$BBOX]}"

ogr2ogr "${ARGS[@]}" "$OUTPUT" "$SRC" "$TYPENAME"

echo ">> Fertig. Layer in der GPKG:"
ogrinfo -so "$OUTPUT" | sed -n '1,40p'
