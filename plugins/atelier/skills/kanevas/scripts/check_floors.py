#!/usr/bin/env python3
"""Check that every layer still holds its minimum number of features (`floor`) after a data step.

Needs: osgeo (GDAL's Python, which QGIS's Python brings), PyYAML, datasources.py next to this file. No QGIS.

    check_floors.py data-sources.yaml [--layer ID] [--after fetch|prepare]

For each layer (or the one named) it counts the features of `file` / `layer`, resolved against the folder of the
data-sources.yaml, and compares the count with `floor.fetch` and `floor.prepare` (or only the step given). Only features
with a geometry that is not empty count: a download cut short, an empty clip extent or a union that came out as NULL
geometry would pass a plain count. Run it right after the step that can break the layer, so the hole is found there and
not on the printed sheet.

Output: one line per layer, `floor ok: <id> <n> ≥ <floor>` (the stricter floor, when both steps are checked), or one
line per broken floor, `floor <id> after <step>: <n> < <floor>`; `floor not checked: <id> has no floor` for a layer
without one. Exit 0; 4 when a floor is broken; 1 on bad input (a YAML that cannot be read, a missing GeoPackage or layer,
an unknown --layer), with an `error:` line and no traceback.

    import check_floors
    check_floors.count_features("data/prepared/roads.gpkg", "roads", "class = 'road'")    # 2
    check_floors.check(ds, root, layer_id="roads", after="prepare")                      # [] or ["floor roads after prepare: 1 < 4"]
    check_floors.run("data-sources.yaml", "prepare", "roads")                           # the lines above through print; the exit code

Both steps count the same `file` / `layer`: `fetch` writes it, `prepare` changes it in place, so `--after fetch` right
after the download catches an empty or broken one before it is prepared.

For a Ruby reader: `str | None` is "a String or nil" (annotations only, nothing is enforced); `raise … from None` drops the
chained original error from the traceback; a list comprehension `[f(x) for x in xs if c]` is `xs.select { c }.map { f }`;
`main(argv)` and `run` return the exit code; `log=print` is a keyword argument whose default is a
function, like `log: method(:puts)`; `ogr.UseExceptions()` makes GDAL raise a RuntimeError instead of returning None.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datasources  # noqa: E402

try:
    from osgeo import ogr
    ogr.UseExceptions()
except ImportError:           # a Python without GDAL: the CLI says what to run instead of a traceback
    ogr = None

import yaml  # noqa: E402  (datasources.py has already stopped with a message when PyYAML is missing)

STEPS = datasources.STEPS
EXIT_BROKEN_FLOOR = 4


def count_features(gpkg: str, layer: str, where: str | None = None) -> int:
    """The features of `layer` in `gpkg` that have a geometry that is not empty, optionally only those matching `where`
    (an OGR SQL attribute filter, `kind = 'wood'`). ValueError when the file or the layer cannot be opened or the filter is wrong."""
    if ogr is None:
        raise ValueError("needs osgeo (GDAL's Python): run it with QGIS's Python")
    try:
        source = ogr.Open(gpkg)
    except RuntimeError:
        source = None
    if source is None:
        raise ValueError(f"cannot open {gpkg}")
    table = source.GetLayerByName(layer)
    if table is None:
        raise ValueError(f"{gpkg} has no layer {layer!r}")
    try:
        if where:
            table.SetAttributeFilter(where)
        count = 0
        for feature in table:
            geometry = feature.GetGeometryRef()
            if geometry is not None and not geometry.IsEmpty():
                count += 1
    except RuntimeError as error:
        raise ValueError(f"{gpkg} {layer!r}: the filter {where!r} fails: {error}") from None
    return count


def measure(ds: dict, root: str, layer_id: str | None = None, after: str | None = None) -> list:
    """[(layer id, features counted or None, {step: floor})] for the layers selected: all, or the one `layer_id`; the
    steps selected: both, or the one in `after`. A layer without `floor` has None and {}; it is not opened. ValueError for
    an unknown layer or step, a floor that is no whole number, a file or layer that cannot be read."""
    if after is not None and after not in STEPS:
        raise ValueError(f"unknown step {after!r}; use {' or '.join(STEPS)}")
    layers = ds.get("layers")
    if not isinstance(layers, list) or not all(isinstance(entry, dict) for entry in layers):
        raise ValueError("layers: needs a list of mappings")
    if layer_id is not None and layer_id not in [entry.get("id") for entry in layers]:
        raise ValueError(f"no layer {layer_id!r} in the data-sources.yaml")
    steps = (after,) if after else STEPS
    found = []
    for entry in layers:
        if layer_id is not None and entry.get("id") != layer_id:
            continue
        name = f"layer {entry.get('id')}"
        if "floor" not in entry:
            found.append((entry.get("id"), None, {}))
            continue
        floor = entry["floor"]
        if not isinstance(floor, dict):
            raise ValueError(f"{name}: floor must be a mapping with fetch and prepare")
        floors = {}
        for step in steps:
            if not datasources.is_count(floor.get(step)):
                raise ValueError(f"{name}: floor.{step} must be a whole number, 0 or more")
            floors[step] = floor[step]
        if not all(isinstance(entry.get(key), str) and entry[key] for key in ("file", "layer")):
            raise ValueError(f"{name}: file and layer are required")
        try:
            count = count_features(os.path.join(root, entry["file"]), entry["layer"])
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        found.append((entry["id"], count, floors))
    return found


def broken(found: list) -> list:
    """The messages of the floors that `measure` found broken: `floor <id> after <step>: <n> < <floor>`."""
    return [f"floor {layer_id} after {step}: {count} < {floor}"
            for layer_id, count, floors in found for step, floor in floors.items() if count < floor]


def check(ds: dict, root: str, layer_id: str | None = None, after: str | None = None) -> list:
    """The broken floors, one message each: `floor <id> after <step>: <n> < <floor>`; [] when all hold. `root` is the
    folder the `file` of each layer is resolved against (the folder of the data-sources.yaml). See `measure` for the errors."""
    return broken(measure(ds, root, layer_id, after))


def run(ds_path: str, after: str | None, layer: str | None = None, *, log=print) -> int:
    """Check the floors of the data-sources.yaml at `ds_path` for the step `after` (None: both), of all layers or the one
    `layer`, and say so line by line through `log`. Returns the exit code: 0, 4 for a broken floor, 1 on bad input.
    run_steps.py calls it after each step."""
    try:
        try:
            ds = datasources.load(ds_path)
        except SystemExit as stop:                                   # load() says "not a data-sources.yaml" this way
            raise ValueError(stop.code) from None
        except (OSError, UnicodeDecodeError) as error:
            raise ValueError(f"cannot read {ds_path}: {getattr(error, 'strerror', None) or error}") from None
        except yaml.YAMLError as error:
            raise ValueError(f"{ds_path}: not valid YAML: {str(error).splitlines()[0]}") from None
        found = measure(ds, os.path.dirname(os.path.abspath(ds_path)), layer, after)
    except ValueError as error:
        log(f"error: {error}")
        return 1
    for layer_id, count, floors in found:
        if count is None:
            log(f"floor not checked: {layer_id} has no floor")
        elif not broken([(layer_id, count, floors)]):
            log(f"floor ok: {layer_id} {count} ≥ {max(floors.values())}")
    failures = broken(found)
    for line in failures:
        log(line)
    return EXIT_BROKEN_FLOOR if failures else 0


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Check the minimum feature counts (`floor`) of data-sources.yaml.")
    parser.add_argument("data_sources", help="data-sources.yaml (format 1.0); the `file` of each layer is relative to its folder")
    parser.add_argument("--layer", help="check this layer only (its id)")
    parser.add_argument("--after", choices=STEPS, help="check the floor of this step only; default both")
    args = parser.parse_args(argv)
    return run(args.data_sources, args.after, args.layer)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
