#!/usr/bin/env python3
"""Make the vector tiles `tiles/<project.name>.pmtiles` of {{name}} ({{product}}) from data-sources.yaml. This file belongs to the project: change it.

Needs: osgeo (GDAL's Python, which QGIS's brings), PyYAML, and for the archive either GDAL's PMTiles driver or tippecanoe. Run it with
QGIS's Python (`make tiles` does):

    python3 build_tiles.py --data-sources data-sources.yaml --out tiles [--zoom "zoom 12 to 16"] [--engine auto|gdal|tippecanoe]

Each layer of data-sources.yaml is read from its `file` / `layer` (the folder of data-sources.yaml is the base), keeps only the
attributes of its `fields` (the field contract: what the style reads), goes to EPSG:3857 and to multi geometries
(PROMOTE_TO_MULTI), and becomes a layer of the archive named like the data layer's `id`: that is the `source-layer` of the style
that build_assets.py writes. A line layer with `labels` has its lines joined first, per (label field, class field) with
LineMerge(Collect(geom)) in the SQLite dialect: MapLibre sets one label per feature and joins nothing, so a street cut into ten
pieces would be named ten times. Lines without a name stay as they are. Only the label and the class field survive that join.

Two engines write the archive. `tippecanoe` (better for large data: it fits each tile to its size limit) gets one GeoJSONSeq file per
layer in EPSG:4326, made from the staged layers in the temp folder and removed afterwards; `gdal` is GDAL's PMTiles driver. `--engine auto`
(the default) takes tippecanoe when it is installed and GDAL otherwise, and the last output line names the engine; `--engine tippecanoe`
without the tool is an error. The command is `tippecanoe -o <archive> --force -Z <min> -z <max> -n <name> -r1 -L <id>:<file> …
*TIPPECANOE_FLAGS`: `-r1` (drop rate 1) keeps every point at every zoom, where tippecanoe would thin the points below the maximum zoom.
TIPPECANOE_FLAGS below is empty: nothing is dropped unless the project says so. A tile that stays too large is an error (the first
line of tippecanoe's complaint and a hint); to thin or drop features, put the options there, a decision about the data (they come
after -r1, so `-r2.5` there thins the points again).

The zoom range of the tiles is that of the product: PRODUCT_ZOOM below ("{{scale}}", the scale of the screen product the project
was made for), or --zoom. Without a range like "zoom 12 to 16" it is DEFAULT_ZOOM and a warning says so. The viewer shows
2 zoom levels more than the tiles have (it stretches the last ones).

Output lines: `<id>: <n> feature(s)` per layer (with the join: `…, <m> after joining the lines`), `→ <file>: <k> layers, zoom a to b (<engine>)`.
Exit 0; 1 on an error (a layer that cannot be read, a field the contract names that the file lacks, no layer with features at all, a
layer id with ':' for tippecanoe, tippecanoe that fails or is asked for and missing; no archive is left behind);
2 when data-sources.yaml cannot be read; 3 when this Python has no osgeo, or the engine is gdal and GDAL lacks the PMTiles driver
(qgis_run.py env), or the kanevas scripts are not in
SKILL_SCRIPTS below or KANEVAS_SCRIPTS (README.md, *When kanevas moves*).

    import build_tiles
    build_tiles.tile_zoom("zoom 12 to 16")       # (12, 16, None); anything else: (10, 16, "no zoom range in the product: …")
    build_tiles.tippecanoe_command("tippecanoe", "tiles/a.pmtiles", [("roads", "0.geojsons")], (12, 16), "a", ())   # the argument list

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `def f(x: str) -> int:` only annotates types (nothing is enforced), `a, b = pair` destructures,
`with … as x:` is a method that yields, `try: … except E:` is `begin … rescue E`, and `[*a, *b]` joins two lists like a splat.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

PRODUCT_ZOOM = "{{scale}}"                   # the scale of the product: "zoom 12 to 16"
SKILL_SCRIPTS = os.environ.get("KANEVAS_SCRIPTS") or "{{skill_scripts}}"   # kanevas scripts/; KANEVAS_SCRIPTS overrides it
ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ZOOM = (10, 16)
ENGINES = ("auto", "gdal", "tippecanoe")
TIPPECANOE_FLAGS = ()                        # more tippecanoe options of this project, e.g. what to drop where a tile gets too large
TIPPECANOE_HINT = ("hint: dropping or thinning features until a tile fits is a project decision about the data: "
                   "put the tippecanoe options for it into TIPPECANOE_FLAGS in build_tiles.py")
TIPPECANOE_FAILURE = re.compile(r"^tile .* size is |did not|could not|cannot|can't|error|failed", re.IGNORECASE)
TIPPECANOE_PROGRESS = re.compile(r"\d+(\.\d+)?%|Read |Merging |Reordering |Choosing |Sorting |\d+ features, ")   # what it prints while it works
if not os.path.isfile(os.path.join(SKILL_SCRIPTS, "qgis_run.py")):  # kanevas moved (an update): one line, not a traceback
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"kanevas scripts not found at {SKILL_SCRIPTS}: set KANEVAS_SCRIPTS to the scripts/ folder of the installed kanevas")
    sys.exit(3)
sys.path.insert(0, SKILL_SCRIPTS)
import qgis_run  # noqa: E402  (stdlib only)
from qgis_run import Stop  # noqa: E402  (the build stops with an exit code and the lines to say)
import web_style  # noqa: E402  (zoom_range, ZOOM_HINT)

try:
    from osgeo import gdal, ogr
    gdal.UseExceptions()
    ogr.UseExceptions()
except ImportError:                          # a Python without GDAL: main says what to run instead of a traceback
    gdal = ogr = None


def tile_zoom(text) -> tuple:
    """(minzoom, maxzoom, warning) of a product's scale like "zoom 12 to 16"; DEFAULT_ZOOM and a warning for anything else."""
    found = web_style.zoom_range(text) if isinstance(text, str) else None
    if found:
        return (*found, None)
    return (*DEFAULT_ZOOM, f"no zoom range in the product (scale {text!r}): tiles for zoom {DEFAULT_ZOOM[0]} to {DEFAULT_ZOOM[1]}")


def quoted(name: str) -> str:
    """An SQL identifier in double quotes."""
    return '"' + name.replace('"', '""') + '"'


def merge_sql(layer: dict) -> str | None:
    """The SQL (SQLite dialect, on a table with a geometry column `geom`) that joins the lines of `layer` per (label, class), or
    None when the layer needs no join: not a line layer, or without `labels`. Lines with no name are selected as they are."""
    labels = layer.get("labels")
    if layer["geometry"] != "line" or not isinstance(labels, dict) or not labels.get("field"):
        return None
    classes = layer.get("classes")
    keys = list(dict.fromkeys([labels["field"], *([classes["field"]] if isinstance(classes, dict) and classes.get("field") else [])]))
    names = ", ".join(quoted(key) for key in keys)
    table, label = quoted(layer["id"]), quoted(labels["field"])
    return (f"SELECT {names}, ST_LineMerge(ST_Collect(geom)) AS geom FROM {table} "
            f"WHERE {label} IS NOT NULL AND {label} <> '' GROUP BY {names} "
            f"UNION ALL SELECT {names}, geom FROM {table} WHERE {label} IS NULL OR {label} = ''")


def check_source(layer: dict, base: str):
    """The OGR layer `file` / `layer` of a data layer, after checking that it holds every field of the contract. Stop (1) if not."""
    where = os.path.join(base, layer["file"])
    try:
        source = ogr.Open(where)
    except RuntimeError:
        source = None
    table = source.GetLayerByName(layer["layer"]) if source is not None else None
    if table is None:
        raise Stop(1, f"error: layer {layer['id']}: cannot read {layer['layer']!r} in {where}")
    definition = table.GetLayerDefn()
    have = {definition.GetFieldDefn(index).GetName() for index in range(definition.GetFieldCount())}
    missing = [name for name in layer["fields"] if name not in have]
    if missing:
        raise Stop(1, f"error: layer {layer['id']}: {where} has no field {', '.join(repr(name) for name in missing)} "
                      "(the fields of data-sources.yaml are the contract)")
    return source, table


def stage_layer(layer: dict, base: str, stage: str, work: str) -> tuple:
    """Write the layer into the GeoPackage `stage` (made when needed): the contract's fields, EPSG:3857, multi geometries, and for
    a labelled line layer the join of merge_sql. (features read, features written)."""
    source, table = check_source(layer, base)
    read = table.GetFeatureCount()
    sql = merge_sql(layer)
    update = {"accessMode": "update"} if os.path.exists(stage) else {}
    common = {"format": "GPKG", "layerName": layer["id"], "geometryType": "PROMOTE_TO_MULTI",
              "layerCreationOptions": ["GEOMETRY_NAME=geom"]}
    try:
        if sql is None:
            result = gdal.VectorTranslate(stage, source, options=gdal.VectorTranslateOptions(
                **common, **update, layers=[layer["layer"]], dstSRS="EPSG:3857", selectFields=list(layer["fields"])))
        else:                                # two steps: a GeoPackage with the geometry column `geom` that the SQL names
            raw = os.path.join(work, f"{layer['id']}.raw.gpkg")
            gdal.VectorTranslate(raw, source, options=gdal.VectorTranslateOptions(
                **{**common, "accessMode": "overwrite"}, layers=[layer["layer"]], dstSRS="EPSG:3857", selectFields=list(layer["fields"]))).FlushCache()
            result = gdal.VectorTranslate(stage, raw, options=gdal.VectorTranslateOptions(
                **common, **update, SQLStatement=sql, SQLDialect="SQLITE"))
        written = result.GetLayerByName(layer["id"]).GetFeatureCount()
        result = None                        # closes the GeoPackage: the next step reads it from disk
    except RuntimeError as error:
        raise Stop(1, f"error: layer {layer['id']}: {str(error).splitlines()[0] if str(error) else 'GDAL failed'}") from None
    return read, written


def name_of(ds: dict) -> str:
    """project.name as the name of the archive (a file name: no folder in it). Stop (1) otherwise."""
    name = ds.get("project", {}).get("name") if isinstance(ds.get("project"), dict) else None
    if not isinstance(name, str) or not name.strip() or any(char in name for char in '/\\:\0') or name.startswith("."):
        raise Stop(1, f"error: project.name {name!r} must be text without / \\ or : and not start with a dot (the archive is named after it)")
    return name.strip()


def tippecanoe_command(tool: str, target: str, layers: list, zoom: tuple, name: str, flags: tuple) -> list:
    """The argument list that makes `target` from `layers` ((id, GeoJSONSeq file) pairs: the layer of the archive is named `id`) for the
    zoom range `zoom`, then the `flags` of the project. `-r1` keeps every point at every zoom (tippecanoe thins points below the maximum
    zoom by default); a flag of the project comes later and wins. Nothing is dropped unless a flag says so."""
    named = [part for layer_id, path in layers for part in ("-L", f"{layer_id}:{path}")]
    return [tool, "-o", target, "--force", "-Z", str(zoom[0]), "-z", str(zoom[1]), "-n", name, "-r1", *named, *flags]


def first_complaint(stderr: str) -> str:
    """The line of tippecanoe's stderr that says what went wrong: the first that looks like a failure (a `tile … size is …` line, or one with
    did not, could not, cannot, can't, error or failed), else the last line besides its progress (it redraws the progress with carriage
    returns and says harmless things like `For layer 0, using name "a"` on the way). `no message` when there is none."""
    lines = [line.strip() for line in re.split(r"[\r\n]+", stderr)]
    lines = [line for line in lines if line and not TIPPECANOE_PROGRESS.match(line)]
    return next((line for line in lines if TIPPECANOE_FAILURE.search(line)), lines[-1] if lines else "no message")


def write_with_tippecanoe(tool: str, stage: str, work: str, staged: list, target: str, zoom: tuple, name: str) -> None:
    """Make `target` with tippecanoe from the staged layers (ids, in the GeoPackage `stage`): a GeoJSONSeq file in EPSG:4326 for each
    in `work`, which goes away with it. Stop (1) with its first complaint and the hint when it fails."""
    files = []
    for index, layer_id in enumerate(staged):
        path = os.path.join(work, f"{index}.geojsons")
        try:
            gdal.VectorTranslate(path, stage, options=gdal.VectorTranslateOptions(
                format="GeoJSONSeq", layers=[layer_id], dstSRS="EPSG:4326")).FlushCache()
        except RuntimeError as error:
            raise Stop(1, f"error: layer {layer_id}: cannot write its GeoJSONSeq: {str(error).splitlines()[0]}") from None
        files.append((layer_id, path))
    command = tippecanoe_command(tool, target, files, zoom, name, TIPPECANOE_FLAGS)
    if os.name == "posix":                   # the layer ids go to tippecanoe as UTF-8 whatever the locale (in the C locale str arguments cannot hold an umlaut)
        command = [part.encode("utf-8") for part in command]
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    except OSError as error:
        raise Stop(1, f"error: tippecanoe cannot be run: {error}") from None
    if done.returncode:
        if os.path.exists(target):
            os.remove(target)
        raise Stop(1, f"error: tippecanoe failed: {first_complaint(done.stderr)}", TIPPECANOE_HINT)


def build(ds: dict, base: str, out: str, zoom: tuple, log=print, engine: str = "auto") -> tuple:
    """Make tiles/<name>.pmtiles in `out` and return (its path, the number of layers in it: those with features, the engine that wrote
    it: "tippecanoe" or "gdal"). `engine` is auto (tippecanoe if installed), gdal or tippecanoe (Stop (1) if it is missing). Stop for
    anything that goes wrong. `log` takes the layer lines."""
    if ogr is None:
        raise Stop(3, "osgeo (GDAL's Python) not found in this Python: run it with QGIS's, python3 qgis_run.py run build_tiles.py ...")
    tippecanoe = qgis_run.tool("tippecanoe") if engine != "gdal" else None
    if engine == "tippecanoe" and not tippecanoe:
        raise Stop(1, "error: --engine tippecanoe: tippecanoe not found (install it, or use --engine auto or gdal)")
    if not tippecanoe and not qgis_run.pmtiles_driver():
        raise Stop(3, qgis_run.PMTILES_MISSING)
    name = name_of(ds)
    layers = ds.get("layers")
    if not isinstance(layers, list) or not layers or not all(isinstance(layer, dict) for layer in layers):
        raise Stop(1, "error: data-sources.yaml has no layers")
    for layer in layers:
        for key in ("id", "file", "layer", "geometry", "fields"):
            if not layer.get(key):
                raise Stop(1, f"error: layer {layer.get('id', '?')}: {key} is missing (data-sources.yaml, format 1.0)")
    if tippecanoe and any(":" in str(layer["id"]) for layer in layers):       # `-L id:file` could not tell the id from the file
        raise Stop(1, f"error: layer {next(str(layer['id']) for layer in layers if ':' in str(layer['id']))!r}: an id with ':' cannot be "
                      "passed to tippecanoe (-L id:file): rename the layer, or use --engine gdal")
    os.makedirs(out, exist_ok=True)
    target = os.path.join(out, f"{name}.pmtiles")
    with tempfile.TemporaryDirectory(prefix="kanevas-tiles-") as work:
        stage = os.path.join(work, "stage.gpkg")
        staged = []
        for layer in layers:
            read, written = stage_layer(layer, base, stage, work)
            log(f"{layer['id']}: {read} feature(s)" + (f", {written} after joining the lines" if merge_sql(layer) else ""))
            if written:
                staged.append(layer["id"])
            else:
                log(f"warning: layer {layer['id']} has no features: it is not in the tiles")
        if not staged:
            raise Stop(1, "error: no layer has features: there are no tiles to make")
        if os.path.exists(target):
            os.remove(target)
        if tippecanoe:
            write_with_tippecanoe(tippecanoe, stage, work, staged, target, zoom, name)
            return target, len(staged), "tippecanoe"
        try:
            gdal.VectorTranslate(target, stage, options=gdal.VectorTranslateOptions(
                format="PMTiles", datasetCreationOptions=[f"MINZOOM={zoom[0]}", f"MAXZOOM={zoom[1]}", f"NAME={name}"])).FlushCache()
        except RuntimeError as error:
            if os.path.exists(target):
                os.remove(target)
            raise Stop(1, f"error: the PMTiles archive cannot be written: {str(error).splitlines()[0]}") from None
    return target, len(staged), "gdal"


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Make the PMTiles archive of the web map (see the top of this file).")
    parser.add_argument("--data-sources", default=os.path.join(ROOT, "data-sources.yaml"), help="data-sources.yaml (default: next to this file)")
    parser.add_argument("--out", default=os.path.join(ROOT, "tiles"), help="the folder of the archive (default tiles/ next to this file)")
    parser.add_argument("--zoom", help=f"the zoom range, 'zoom 12 to 16' (default: the product's, {PRODUCT_ZOOM!r})")
    parser.add_argument("--engine", choices=ENGINES, default="auto",
                        help="what writes the archive: tippecanoe, GDAL's PMTiles driver, or (auto, the default) tippecanoe if it is installed")
    args = parser.parse_args(argv)
    try:
        if args.zoom is not None and web_style.zoom_range(args.zoom) is None:
            raise Stop(1, f"error: --zoom {args.zoom!r} is not {web_style.ZOOM_HINT}")
        low, high, warning = tile_zoom(PRODUCT_ZOOM if args.zoom is None else args.zoom)
        if warning:
            print(f"warning: {warning}")
        import datasources                               # needs PyYAML: it stops with a message when that is missing
        try:
            ds = datasources.load(args.data_sources)
        except (OSError, datasources.yaml.YAMLError) as error:
            raise Stop(2, f"cannot read {args.data_sources}: {error}") from None
        target, filled, engine = build(ds, os.path.dirname(os.path.abspath(args.data_sources)), args.out, (low, high), engine=args.engine)
    except Stop as stop:
        for line in stop.lines:
            print(line)
        return stop.code
    print(f"→ {target}: {filled} layers, zoom {low} to {high} ({engine})")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
