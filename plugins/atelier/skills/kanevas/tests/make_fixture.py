#!/usr/bin/env python3
"""Write the geodata of the synthetic mini project: one GeoPackage, seven layers, invented places.

Needs: osgeo (GDAL's Python, which QGIS's Python brings). No QGIS. Without osgeo, OSGEO is False and `make` raises.

    python3 tests/make_fixture.py OUT_DIR       writes OUT_DIR/mini.gpkg
    import make_fixture; make_fixture.make(out_dir) -> path of mini.gpkg

The layers and fields are the ones tests/fixtures/mini/data-sources.yaml names. EPSG:25833, around (400000, 5800000).
.gpkg files are ignored by git: the tests write this one at run time.

    water       2 polygons                       name
    landcover   5 polygons                       kind: wood x2, heath x2, bog x1 (bog has no class: it falls to `else`)
    roads       4 lines                          class: road x2, track x2
    places      2 points                         name: Kieselbach, Brunnhagen
    sights      1 point                          name
    streets     7 lines                          name: the street index (grid_index) sorts them by DIN 5007-1:
                                                 Ährenweg, Am Quellsee (two features, two cells), Brunnhagener Straße,
                                                 Öhrchenstraße, Zollhaus, and one without a name
    empty       0 features (the floors refuse it)

In the grid of the project extent (6 x 4 cells of 1 km, A1 at the top left; tests/test_grid_index.py) the streets lie in
Ährenweg A4, Am Quellsee B3 and C3, Brunnhagener Straße B3, C2 and C3, Öhrchenstraße E2, Zollhaus F1, the one without a
name E2. The town plan grows the extent to its map box, [399662.5, 5799750, 406337.5, 5804250] (267 x 180 mm at
1:25000), in a grid of 7 x 5 cells of 953.57 x 900 m from its top-left corner: there the streets lie in Ährenweg A4 and B4,
Am Quellsee B4 and C4, Brunnhagener Straße B3, B4 and C3, Öhrchenstraße E2 and F2, Zollhaus F2, G1 and G2, the one without
a name E3 and F3; the places Kieselbach B4, Brunnhagen F2. The data reach from 0 to 5900 m east and 300 to 4000 m north of
(X0, Y0), so they end inside that frame on every side.

For a Ruby reader: a tuple (a, b) is a frozen Array; `for name, wkt, attrs in rows:` destructures each row like
`rows.each { |name, wkt, attrs| … }`; `try: … except ImportError:` is `begin; require …; rescue LoadError`.
"""
import atexit
import os
import shutil
import sys
import tempfile

try:
    from osgeo import ogr, osr
    ogr.UseExceptions()
    osr.UseExceptions()
    OSGEO = True
except ImportError:           # a Python without GDAL: the tests that need the data skip themselves
    OSGEO = False

EPSG = 25833
X0, Y0 = 400000, 5800000      # the south-west corner of the invented area


def box(x: int, y: int, w: int, h: int) -> str:
    """WKT of a rectangle: its south-west corner offset from (X0, Y0), width and height in metres."""
    x, y = X0 + x, Y0 + y
    return f"POLYGON(({x} {y},{x + w} {y},{x + w} {y + h},{x} {y + h},{x} {y}))"


def line(*points: tuple) -> str:
    return "LINESTRING(" + ",".join(f"{X0 + x} {Y0 + y}" for x, y in points) + ")"


def point(x: int, y: int) -> str:
    return f"POINT({X0 + x} {Y0 + y})"


# layer name → (geometry type name, {field: OGR type name}, rows of (WKT, {field: value}))
LAYERS = {
    "water": ("Polygon", {"name": "String"}, [
        (box(1500, 1200, 500, 350), {"name": "Quellsee"}),
        (box(4200, 2600, 260, 180), {"name": "Hirschteich"})]),
    "landcover": ("Polygon", {"kind": "String"}, [
        (box(300, 2200, 1700, 1400), {"kind": "wood"}),
        (box(3600, 300, 1800, 1300), {"kind": "wood"}),
        (box(2300, 1900, 1200, 1100), {"kind": "heath"}),
        (box(300, 300, 1000, 900), {"kind": "heath"}),
        (box(4000, 2900, 700, 600), {"kind": "bog"})]),
    "roads": ("LineString", {"class": "String"}, [
        (line((0, 1000), (1200, 1050), (2600, 1500), (4500, 2900)), {"class": "road"}),
        (line((1200, 1050), (1300, 3000), (1700, 4000)), {"class": "road"}),
        (line((2600, 1500), (3000, 2400), (3300, 3500)), {"class": "track"}),
        (line((4500, 2900), (5300, 2500), (5900, 2700)), {"class": "track"})]),
    "places": ("Point", {"name": "String"}, [
        (point(1200, 1050), {"name": "Kieselbach"}),
        (point(4500, 2900), {"name": "Brunnhagen"})]),
    "sights": ("Point", {"name": "String"}, [
        (point(2750, 1650), {"name": "Kapelle am Quellsee"})]),
    "streets": ("LineString", {"name": "String"}, [
        (line((300, 700), (900, 800)), {"name": "\u00c4hrenweg"}),
        (line((1450, 1150), (1950, 1150)), {"name": "Am Quellsee"}),
        (line((2050, 1250), (2500, 1350)), {"name": "Am Quellsee"}),
        (line((1200, 1050), (1800, 1900), (2300, 2100)), {"name": "Brunnhagener Stra\u00dfe"}),
        (line((4250, 2650), (4700, 2850)), {"name": "\u00d6hrchenstra\u00dfe"}),
        (line((5300, 3200), (5850, 3400)), {"name": "Zollhaus"}),
        (line((4300, 2300), (4700, 2450)), {})]),                   # no name: the index counts it and leaves it out
    "empty": ("Polygon", {"name": "String"}, []),
}
OGR_TYPES = {"String": "OFTString", "Integer": "OFTInteger", "Real": "OFTReal"}


def scratch_dir() -> str:
    """A new temp folder that is removed when this process ends: for the snippets that run in QGIS's Python, where no test
    can `addCleanup`. (A test of its own process makes its folder with mkdtemp and `addCleanup(shutil.rmtree, …)`.)"""
    folder = tempfile.mkdtemp(prefix="kanevas-snippet-")
    atexit.register(shutil.rmtree, folder, True)
    return folder


def make(out_dir: str) -> str:
    """Write OUT_DIR/mini.gpkg (replacing one that is there) and return its path."""
    if not OSGEO:
        raise RuntimeError("osgeo is not installed: run this with QGIS's Python (make_fixture needs GDAL)")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "mini.gpkg")
    if os.path.exists(path):
        os.remove(path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(EPSG)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)      # x, y as written
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    for name, (geometry, fields, rows) in LAYERS.items():
        layer = ds.CreateLayer(name, srs, getattr(ogr, f"wkb{geometry}"))
        for field, kind in fields.items():
            layer.CreateField(ogr.FieldDefn(field, getattr(ogr, OGR_TYPES[kind])))
        for wkt, attributes in rows:
            feature = ogr.Feature(layer.GetLayerDefn())
            feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
            for field, value in attributes.items():
                feature.SetField(field, value)
            layer.CreateFeature(feature)
    ds = None                                                        # closes and flushes the file
    return path


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("usage: make_fixture.py OUT_DIR")
    print(make(sys.argv[1]))
