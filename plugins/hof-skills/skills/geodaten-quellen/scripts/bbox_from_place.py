#!/usr/bin/env python3
"""bbox_from_place.py — Bounding-Box um einen Punkt/Ort erzeugen.

Liefert eine gepufferte Bounding-Box, die man direkt an wfs_to_gpkg.sh (-b) oder
an Download-APIs (OpenTopography, Overpass) weitergeben kann.

Zwei Modi:
  1) Aus Koordinaten (kein Netz nötig):
       python bbox_from_place.py --lon 7.729 --lat 50.139 --buffer 2000 --crs EPSG:25832
  2) Aus einem Ortsnamen/PLZ (Nominatim-Geokodierung, Netz nötig):
       python bbox_from_place.py --place "56355 Diethardt" --buffer 3000 --crs EPSG:25832

Ausgabe:
  - "xmin ymin xmax ymax" im Ziel-CRS (für -b bei wfs_to_gpkg.sh)
  - zusätzlich die WGS84-BBox "west south east north" (für Overpass/OpenTopography)

Abhängigkeiten: pyproj (Reprojektion). Arch: sudo pacman -S python-pyproj
Geokodierung nutzt urllib (Standardbibliothek), Dienst: Nominatim (OSM).
Bitte Nominatim-Nutzungsregeln beachten (1 Anfrage/s, aussagekräftiger User-Agent).
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request


def geocode(place: str):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": place, "format": "json", "limit": 1}
    )
    req = urllib.request.Request(url, headers={
        "User-Agent": "geodaten-quellen-skill/1.0 (QGIS helper)"
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if not data:
        raise SystemExit(f"Keine Geokodierung für '{place}' gefunden.")
    return float(data[0]["lon"]), float(data[0]["lat"])


def buffer_wgs84(lon, lat, meters):
    """Grobe Grad-Umrechnung des Puffers (für die WGS84-BBox-Ausgabe)."""
    import math
    dlat = meters / 111320.0
    dlon = meters / (111320.0 * math.cos(math.radians(lat)) or 1e-9)
    return lon - dlon, lat - dlat, lon + dlon, lat + dlat


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--place", help="Ortsname oder PLZ (Geokodierung)")
    src.add_argument("--lonlat", nargs=2, type=float, metavar=("LON", "LAT"),
                     help="Koordinaten in WGS84")
    p.add_argument("--lon", type=float, help="alternativ zu --lonlat")
    p.add_argument("--lat", type=float, help="alternativ zu --lonlat")
    p.add_argument("--buffer", type=float, default=2000,
                   help="Puffer in Metern (Default 2000)")
    p.add_argument("--crs", default="EPSG:25833",
                   help="Ziel-CRS der metrischen BBox (Default 25833 = Brandenburg)")
    args = p.parse_args()

    if args.place:
        lon, lat = geocode(args.place)
    elif args.lonlat:
        lon, lat = args.lonlat
    elif args.lon is not None and args.lat is not None:
        lon, lat = args.lon, args.lat
    else:
        p.error("Punkt fehlt: --place, --lonlat oder --lon/--lat angeben.")
        return

    west, south, east, north = buffer_wgs84(lon, lat, args.buffer)

    print(f"# Punkt: lon={lon:.6f} lat={lat:.6f}, Puffer {args.buffer:.0f} m")
    print(f"# WGS84-BBox (west south east north) — für Overpass/OpenTopography:")
    print(f"{west:.6f} {south:.6f} {east:.6f} {north:.6f}")

    try:
        from pyproj import Transformer
    except ImportError:
        print("\n# pyproj nicht installiert -> metrische BBox übersprungen.",
              file=sys.stderr)
        print("# Arch: sudo pacman -S python-pyproj", file=sys.stderr)
        return

    tr = Transformer.from_crs("EPSG:4326", args.crs, always_xy=True)
    xs, ys = [], []
    for cx, cy in [(west, south), (east, south), (east, north), (west, north)]:
        x, y = tr.transform(cx, cy)
        xs.append(x); ys.append(y)
    print(f"\n# BBox in {args.crs} (xmin ymin xmax ymax) — für wfs_to_gpkg.sh -b:")
    print(f'-b "{min(xs):.1f} {min(ys):.1f} {max(xs):.1f} {max(ys):.1f}" -s {args.crs}')


if __name__ == "__main__":
    main()
