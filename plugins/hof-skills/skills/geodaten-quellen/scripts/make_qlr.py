#!/usr/bin/env python3
"""make_qlr.py — .qlr-Layerdefinition für einen Online-Dienst erzeugen.

Baut eine QGIS-Layerdefinitionsdatei (.qlr) für WMS, WMTS, XYZ oder WFS, die man
in QGIS 4.0 nur noch ins Projekt zieht (Layer -> Layerdefinitionsdatei
hinzufügen, oder Drag&Drop). Die .qlr enthält die Verbindung, NICHT die Daten —
ideal für Büro/Online. Für den OFFLINE-Feldeinsatz auf QField besser einen
GeoPackage-Snapshot erzeugen (siehe wfs_to_gpkg.sh).

Beispiele:
  # Brandenburg DOP20c als WMS
  python make_qlr.py wms \
    --url https://isk.geobasis-bb.de/ows/dop20c_wms \
    --layers bebb_dop20c --crs EPSG:25833 \
    --name "DOP20c Brandenburg" -o dop20c.qlr

  # XYZ-Kachel (basemap.de grau)
  python make_qlr.py xyz \
    --url "https://sgx.geodatenzentrum.de/wmts_basemapde/tile/1.0.0/de_basemapde_web_raster_grau/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png" \
    --zmin 0 --zmax 19 --name "basemap.de grau" -o basemapde_grau.qlr

  # WFS-Vektor (BfN FFH-Gebiete)
  python make_qlr.py wfs \
    --url https://geodienste.bfn.de/ogc/wfs/schutzgebiet \
    --typename Fauna_Flora_Habitat_Gebiete --crs EPSG:25832 \
    --name "FFH-Gebiete (BfN)" -o ffh.qlr

Hinweis: .qlr ist reines XML. Diese Erzeugung ist bewusst minimal gehalten
(Verbindung + Standardsymbologie). Beim ersten Einsatz einmal in QGIS prüfen.
"""
import argparse
import html
import sys
import uuid


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def layer_id(name: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in name)
    return f"{safe}_{uuid.uuid4().hex[:12]}"


def srs_block(authid: str) -> str:
    # Minimaler SRS-Block; QGIS löst die Definition über die authid (EPSG:xxxx) auf.
    if not authid:
        return "<srs><spatialrefsys><authid></authid></spatialrefsys></srs>"
    return (
        "<srs><spatialrefsys>"
        f"<authid>{esc(authid)}</authid>"
        "</spatialrefsys></srs>"
    )


def build_wms_source(url: str, layers: str, crs: str, img_format: str) -> str:
    parts = [
        f"crs={crs}" if crs else "",
        "dpiMode=7",
        f"format={img_format}",
        f"layers={layers}",
        "styles=",
        f"url={url}",
    ]
    return "&".join(p for p in parts if p)


def build_xyz_source(url: str, zmin: int, zmax: int) -> str:
    return f"type=xyz&url={url}&zmax={zmax}&zmin={zmin}"


def build_wfs_source(url: str, typename: str, crs: str, version: str) -> str:
    crs_part = f"srsname='{crs}' " if crs else ""
    return (
        f"pagingEnabled='true' preferCoordinatesForWfsT11='false' "
        f"restrictToRequestBBOX='1' {crs_part}"
        f"typename='{typename}' url='{url}' version='{version}'"
    )


def make_qlr(kind, source, provider, ltype, name, authid):
    lid = layer_id(name)
    s = esc(source)
    n = esc(name)
    if ltype == "raster":
        maplayer = (
            f'<maplayer type="raster" hasScaleBasedVisibilityFlag="0">'
            f"<id>{lid}</id>"
            f"<datasource>{s}</datasource>"
            f"<layername>{n}</layername>"
            f"{srs_block(authid)}"
            f"<provider>{provider}</provider>"
            f"</maplayer>"
        )
    else:  # vector
        maplayer = (
            f'<maplayer type="vector" geometry="Unknown">'
            f"<id>{lid}</id>"
            f"<datasource>{s}</datasource>"
            f"<layername>{n}</layername>"
            f"{srs_block(authid)}"
            f'<provider encoding="UTF-8">{provider}</provider>'
            f"</maplayer>"
        )
    return (
        "<!DOCTYPE qgis-layer-definition>\n"
        '<qlr>\n'
        "  <layer-tree-group expanded=\"1\" checked=\"Qt::Checked\">\n"
        "    <customproperties/>\n"
        f'    <layer-tree-layer expanded="1" providerKey="{provider}" '
        f'checked="Qt::Checked" id="{lid}" source="{s}" name="{n}">\n'
        "      <customproperties/>\n"
        "    </layer-tree-layer>\n"
        "  </layer-tree-group>\n"
        f"  <maplayers>\n    {maplayer}\n  </maplayers>\n"
        "</qlr>\n"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="kind", required=True)

    w = sub.add_parser("wms", help="WMS/WMTS-Rasterdienst")
    w.add_argument("--url", required=True)
    w.add_argument("--layers", required=True, help="Layername(n), kommagetrennt")
    w.add_argument("--crs", default="", help="z.B. EPSG:25833")
    w.add_argument("--format", default="image/png", dest="img_format")

    x = sub.add_parser("xyz", help="XYZ-Kacheldienst")
    x.add_argument("--url", required=True, help="mit {z}/{x}/{y}")
    x.add_argument("--zmin", type=int, default=0)
    x.add_argument("--zmax", type=int, default=19)
    x.add_argument("--crs", default="EPSG:3857")

    f = sub.add_parser("wfs", help="WFS/OAPIF-Vektordienst")
    f.add_argument("--url", required=True)
    f.add_argument("--typename", required=True)
    f.add_argument("--crs", default="", help="z.B. EPSG:25833")
    f.add_argument("--version", default="2.0.0")

    for parser in (w, x, f):
        parser.add_argument("--name", required=True, help="Anzeigename des Layers")
        parser.add_argument("-o", "--output", required=True, help="Ziel-.qlr")

    args = p.parse_args()

    if args.kind == "wms":
        src = build_wms_source(args.url, args.layers, args.crs, args.img_format)
        xml = make_qlr("wms", src, "wms", "raster", args.name, args.crs)
    elif args.kind == "xyz":
        src = build_xyz_source(args.url, args.zmin, args.zmax)
        xml = make_qlr("xyz", src, "wms", "raster", args.name, args.crs)
    elif args.kind == "wfs":
        src = build_wfs_source(args.url, args.typename, args.crs, args.version)
        xml = make_qlr("wfs", src, "WFS", "vector", args.name, args.crs)
    else:
        p.error("unbekannter Diensttyp")
        return

    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(xml)
    print(f">> {args.output} geschrieben ({args.kind}, '{args.name}').")
    print(">> In QGIS: Layer -> 'Layerdefinitionsdatei hinzufügen' oder Drag&Drop.")


if __name__ == "__main__":
    sys.exit(main())
