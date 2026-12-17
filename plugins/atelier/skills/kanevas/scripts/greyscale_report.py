#!/usr/bin/env python3
"""Find which content classes actually touch in the data, whether their print greys tell them apart, and what imhof should be told.

Needs: osgeo (GDAL's Python, which QGIS's Python brings), PyYAML, numpy, tokens_io.py, map_assets.py and datasources.py next
to this file. No QGIS. A report only: it changes neither the tokens nor the data (and never imhof's files).

    greyscale_report.py --data-sources data-sources.yaml --tokens tokens.json [--extent X0,Y0,X1,Y1] [--out greyscale-report.md] [--check]

The rule is imhof's, the one function that both use (map_assets.areas_distinguishable, too_light, declared_pairs): two areas that
touch differ by 0.05 in luma (Rec. 709 on the fill mixed with the ground) or one has a form feature (a hatch, a pattern, an
outline that differs from both tones), and a tint with meaning is no lighter than 0.88. imhof checks it for the pairs the tokens
name in `touches`; this reports it for the pairs that touch in the data.

How the touching is found: for every polygon layer of data-sources.yaml the features inside the frame (--extent, default the
project extent of data-sources.yaml, in the project CRS) are read once, each asks the GeoPackage's spatial index (OGR
SetSpatialFilterRect on the feature's envelope grown by 0.5 m) for its neighbours in every polygon layer, and the geometry
distance is measured only for a neighbour of another class and only until the class pair has been found once. So the cost is
one index query per feature, not all pairs; a layer in a format without a spatial index (GeoJSON) is scanned per query. A
feature counts when it reaches into the frame (a pair that touches just outside it is also seen if both polygons reach in).
Distance <= 0.5 m. A layer whose `crs` is not the project's is not checked and the report says so.

A style whose tokens say `print.greyscale: false` has opted out, as for imhof: the report says the check is off, nothing is tested
or suggested, and the exit code is 0 also with --check.

Output: the report, and on the console one line `greyscale: <class> and <class> merge ...` per touching pair that is too alike
(with its suggestion) plus `wrote <file> (...)`. Exit 0; with --check 1 when a touching pair merges in grey; 1 also on bad
input, and when the report cannot be written (`error: cannot write <file>: …`; an `error:` line, no traceback).

    import greyscale_report
    pairs = greyscale_report.touching_pairs(ds, root, T, frame)     # {(class a, class b): (x, y) of one place where they touch}

For a Ruby reader: a dict is a Hash, `frozenset((a, b))` is a Set that can be a Hash key, `sorted(...)` returns a new Array;
`ogr.UseExceptions()` makes GDAL raise instead of
returning nil; `main(argv)` returns the exit code.
"""
import argparse
import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datasources  # noqa: E402
import map_assets  # noqa: E402
import tokens_io  # noqa: E402
from colorspace import luma  # noqa: E402

try:
    from osgeo import ogr
    ogr.UseExceptions()
except ImportError:           # a Python without GDAL: the CLI says what to run instead of a traceback
    ogr = None

import yaml  # noqa: E402  (datasources.py has already stopped with a message when PyYAML is missing)

TOUCH_M = 0.5                  # two polygons whose distance is at most this touch
DEFAULT_OUT = "greyscale-report.md"


# ---------------------------------------------------------------- the classes and their greys

def area_classes(T: tokens_io.Tokens, ds: dict) -> dict:
    """{content class: (symbol id, symbol object)} for the classes whose symbol is an area ("symbol.wood"); a class whose
    symbol is a line, a point, a special or a label is left out. Only classes data-sources.yaml uses."""
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    used = {name for layer in ds.get("layers") or [] if isinstance(layer, dict) and layer.get("geometry") == "polygon"
            for name in layer_classes(layer)}
    found = {}
    for name, entry in datasources.content_classes(T).items():
        group = datasources.symbol_group(entry, groups)
        symbol = tokens_io.ext(group).get("symbol") if group is not None else None
        if name in used and isinstance(symbol, dict) and symbol.get("form") == "area":
            found[name] = (tokens_io.ALIAS.match(entry["symbol"]).group(1), symbol)
    return found


def layer_classes(layer: dict) -> list:
    """The content classes a layer draws, in the order of the file (the else class last)."""
    try:
        return [name for name, *_ in datasources.class_conditions(layer)]
    except (KeyError, TypeError, AttributeError):
        return []


def class_of(layer: dict):
    """A function that takes an OGR feature of `layer` and gives its content class: the class its field value is mapped to, else
    the else class (also for a NULL); the one class of a layer with `content`."""
    conditions = datasources.class_conditions(layer)
    if conditions[0][1] == "all":
        return lambda feature: conditions[0][0]
    field = conditions[0][2]
    by_value = {str(value): name for name, kind, _field, value in conditions if kind == "equals"}
    other = conditions[-1][0]

    def classify(feature) -> str:
        value = feature.GetField(field) if feature.GetFieldIndex(field) >= 0 else None
        return by_value.get(str(value), other) if value is not None else other

    return classify


def grey_facts(T: tokens_io.Tokens, classes: dict) -> tuple:
    """({class: area_facts}, ground hex): what the rule needs of each class, with the ground mixed in as imhof does."""
    ground = map_assets.print_settings(T)["ground_hex"] or "#ffffff"
    return {name: map_assets.area_facts(T, symbol, ground) for name, (_id, symbol) in classes.items()}, ground


# ---------------------------------------------------------------- the data

def frame_of(ds: dict, extent: str | None) -> tuple:
    """(xmin, ymin, xmax, ymax) in the project CRS: `extent` ("x0,y0,x1,y1"), else the project extent of data-sources.yaml.
    ValueError when neither is usable."""
    if extent is not None:
        try:
            frame = tuple(float(part) for part in extent.split(","))
        except ValueError:
            frame = ()
    else:
        given = (ds.get("project") or {}).get("extent")
        frame = tuple(float(v) for v in given) if isinstance(given, list) and all(isinstance(v, (int, float)) for v in given) else ()
    if len(frame) != 4 or not (frame[0] < frame[2] and frame[1] < frame[3]):
        raise ValueError("the frame needs four numbers xmin,ymin,xmax,ymax with min below max: give --extent, "
                         "or project.extent in data-sources.yaml")
    return frame


def open_layers(ds: dict, root: str, wanted: dict) -> tuple:
    """([(layer id, OGR layer, classify function)], [not-checked lines]) for the polygon layers that draw an area class of `wanted`.
    ValueError for a file or layer that cannot be opened."""
    project_crs = str((ds.get("project") or {}).get("crs", "")).upper()
    opened, skipped, keep = [], [], []
    for entry in ds.get("layers") or []:
        if not isinstance(entry, dict) or entry.get("geometry") != "polygon" or not set(layer_classes(entry)) & set(wanted):
            continue
        if project_crs and str(entry.get("crs", "")).upper() != project_crs:
            skipped.append(f"not checked: layer {entry.get('id')} is in {entry.get('crs')}, the project in {project_crs}")
            continue
        path = os.path.join(root, entry["file"])
        try:
            source = ogr.Open(path)
        except RuntimeError:
            source = None
        table = source.GetLayerByName(entry["layer"]) if source is not None else None
        if table is None:
            raise ValueError(f"layer {entry.get('id')}: cannot open {entry['layer']!r} in {path}")
        keep.append(source)                                           # a data source closes when it is dropped
        opened.append((entry["id"], table, class_of(entry)))
    return opened, skipped, keep


def touching_pairs(ds: dict, root: str, T: tokens_io.Tokens, frame: tuple) -> tuple:
    """({frozenset of two area classes: (x, y) of one place where they touch}, [not-checked lines]).

    Two classes touch when a polygon of one is at most TOUCH_M metres from a polygon of the other, both reaching into `frame`.
    See the top of this file for how this stays one index query per feature. ValueError as open_layers."""
    classes = area_classes(T, ds)
    layers, skipped, keep = open_layers(ds, root, classes)
    found = {}
    wanted = set(classes)
    possible = len(wanted) * (len(wanted) - 1) // 2
    xmin, ymin, xmax, ymax = frame

    def scan() -> None:
        for _id, table, classify in layers:
            table.SetSpatialFilterRect(xmin, ymin, xmax, ymax)
            features = [(feature.GetFID(), classify(feature), feature.GetGeometryRef().Clone())
                        for feature in table if feature.GetGeometryRef() is not None and not feature.GetGeometryRef().IsEmpty()]
            for _other_id, other, other_classify in layers:
                for fid, name, geometry in features:
                    if name not in wanted:
                        continue
                    west, east, south, north = geometry.GetEnvelope()
                    other.SetSpatialFilterRect(west - TOUCH_M, south - TOUCH_M, east + TOUCH_M, north + TOUCH_M)
                    for neighbour in other:
                        kind = other_classify(neighbour)
                        pair = frozenset((name, kind))
                        if kind not in wanted or len(pair) < 2 or pair in found or (other is table and neighbour.GetFID() == fid):
                            continue
                        reach = neighbour.GetGeometryRef()
                        if reach is None or reach.IsEmpty() or not reaches(reach, frame):
                            continue
                        if geometry.Distance(reach) <= TOUCH_M:
                            centre = geometry.Centroid()
                            found[pair] = (round(centre.GetX(), 1), round(centre.GetY(), 1))
                            if len(found) == possible:
                                return                                  # every pair of classes is there: nothing more to find
                other.SetSpatialFilterRect(xmin, ymin, xmax, ymax)

    scan()
    del keep
    return found, skipped


def reaches(geometry, frame: tuple) -> bool:
    """True if the envelope of `geometry` meets the frame."""
    west, east, south, north = geometry.GetEnvelope()
    return west <= frame[2] and east >= frame[0] and south <= frame[3] and north >= frame[1]


# ---------------------------------------------------------------- the verdict

def judge(T: tokens_io.Tokens, ds: dict, found: dict) -> tuple:
    """(rows, tints): a row for each touching pair of classes with the rule applied, and the classes with a tint too light.

    A row is a dict: first, second (class), first_symbol, second_symbol (symbol ids), first_luma, second_luma, gap (None without a
    solid fill to compare), form (a form feature in either), declared (named in `touches`), verdict "ok", "merge" or "not compared",
    place. Two classes that share one symbol are no pair (they look the same on purpose)."""
    classes = area_classes(T, ds)
    facts, ground = grey_facts(T, classes)
    areas = dict(symbol_objects(T))
    declared = map_assets.declared_pairs(T, areas, {where for where, _symbol in symbol_objects(T, None)})
    rows = []
    for pair, place in found.items():
        first, second = sorted(pair, key=lambda name: list(classes).index(name))
        (first_symbol, _a), (second_symbol, _b) = classes[first], classes[second]
        if first_symbol == second_symbol:
            continue
        a, b = facts[first], facts[second]
        form = a["form"] or b["form"]
        if a["tone"] is None or b["tone"] is None:
            verdict, gap = ("ok" if form else "not compared"), None
        else:
            distinct, gap = map_assets.areas_distinguishable(a, b)
            verdict = "ok" if distinct else "merge"
        rows.append({"first": first, "second": second, "first_symbol": first_symbol, "second_symbol": second_symbol,
                     "first_luma": None if a["tone"] is None else luma(a["tone"]),
                     "second_luma": None if b["tone"] is None else luma(b["tone"]),
                     "gap": gap, "form": form, "declared": frozenset((first_symbol, second_symbol)) in declared,
                     "verdict": verdict, "place": place})
    tints = [(name, mixed) for name, area in facts.items() for colour, mixed in area["fills"] if map_assets.too_light(colour, mixed, ground)]
    return rows, tints


def symbol_objects(T: tokens_io.Tokens, forms: tuple | None = ("area",)) -> list:
    """(id, symbol object) of every symbol group of the tokens whose form is one of `forms` (any form: None), id like "symbol.wood"."""
    found = []
    for path, group in tokens_io.groups_with(T.data, "symbol"):
        symbol = tokens_io.ext(group)["symbol"]
        if isinstance(symbol, dict) and (forms is None or symbol.get("form") in forms):
            found.append((".".join(path), symbol))
    return found


def suggestions(rows: list) -> list:
    """What to tell imhof: [(symbol id, [symbol ids to add to its `touches`])] for the touching pairs that merge in grey and that
    no symbol names yet. The pair is put on the symbol of the class that comes first in the tokens' `content` list."""
    wanted = {}
    for row in rows:
        if row["verdict"] == "merge" and not row["declared"]:
            wanted.setdefault(row["first_symbol"], []).append(row["second_symbol"])
    return list(wanted.items())


def short(symbol_id: str) -> str:
    return symbol_id.removeprefix("symbol.")


def metres(value: float) -> str:
    """5800000.0 → '5800000', 401250.55 → '401250.55': a coordinate without an exponent or a trailing zero."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def luma_text(value) -> str:
    return "-" if value is None else f"{value:.2f}"


def write_off_report(path: str, source: str) -> None:
    """The report of a style that opted out of the greyscale check (print.greyscale false): it says so and shows no verdict."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Greyscale report\n\nData: " + source + "\n\nThe greyscale check is off: print.greyscale is false in the tokens, so "
                "this style is not meant to read in grey print. Nothing was tested; no touching test ran and nothing is suggested "
                "to imhof. Set print.greyscale to true (or remove it) and run this again to check.\n")


def write_report(path: str, source: str, frame: tuple, rows: list, tints: list, skipped: list, problems: list) -> None:
    """The Markdown report: the frame and the rule, a row for each touching pair, the suggestions for imhof, the tints, what was
    not checked."""
    lines = ["# Greyscale report", "",
             f"Data: {source}",
             f"Frame: {', '.join(metres(v) for v in frame)} (project CRS)",
             f"Touching: distance <= {TOUCH_M} m inside the frame, found with the layer's spatial index (one query per feature)",
             f"Rule (imhof's check_greyscale): luma gap >= {map_assets.LUMA_STEP_MIN} or a form feature; a tint no lighter than {map_assets.LUMA_TINT_MAX}",
             "", "## Touching classes", ""]
    if rows:
        lines += ["| class | class | luma | luma | gap | form | in touches | verdict | where |", "|---|---|---|---|---|---|---|---|---|"]
        for row in sorted(rows, key=lambda r: (r["verdict"] != "merge", r["first"], r["second"])):
            lines.append(f"| {row['first']} | {row['second']} | {luma_text(row['first_luma'])} | {luma_text(row['second_luma'])} | "
                         f"{luma_text(row['gap'])} | {'yes' if row['form'] else 'no'} | {'yes' if row['declared'] else 'no'} | "
                         f"{row['verdict']} | {metres(row['place'][0])}, {metres(row['place'][1])} |")
    else:
        lines.append("no two classes touch in the data")
    lines += ["", "## Suggestions for imhof", ""]
    found = suggestions(rows)
    if found:
        lines += ["Tailoring decisions, not changes: this report touched no file. Each pair touches in the data, merges in grey print "
                  "and no symbol names it in `touches`. Name it, and imhof's check asks for a hatch, a pattern, an outline or a "
                  "different tone:", ""]
        lines += [f'- {symbol}: add "touches": [{", ".join(chr(34) + short(other) + chr(34) for other in others)}]' for symbol, others in found]
    else:
        lines.append("none")
    declared_merge = [row for row in rows if row["verdict"] == "merge" and row["declared"]]
    if declared_merge:
        lines += ["", "Named in `touches` and still alike (imhof's check fails on these):", ""]
        lines += [f"- {row['first_symbol']} and {row['second_symbol']}" for row in declared_merge]
    lines += ["", "## Tints", ""]
    lines += [f"- {name}: luma {luma(mixed):.2f} > {map_assets.LUMA_TINT_MAX} ({mixed})" for name, mixed in tints] if tints else ["none lighter than the limit"]
    lines += ["", "## Not checked", ""]
    lines += [f"- {line}" for line in [*skipped, *problems]] if skipped or problems else ["nothing"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- the command

@contextlib.contextmanager
def writing(path: str):
    """`with writing(path):` turns an OSError of the block (no permission, a folder in the way, a full disk) into a
    ValueError `cannot write <path>: <what the system says>`, which main() prints as an error line."""
    try:
        yield
    except OSError as error:
        raise ValueError(f"cannot write {path}: {error.strerror or error}") from None


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Report which content classes touch in the data and whether their greys tell them apart.")
    parser.add_argument("--data-sources", required=True, help="data-sources.yaml (format 1.0); the `file` of each layer is relative to its folder")
    parser.add_argument("--tokens", required=True, help="tokens.json of the style")
    parser.add_argument("--extent", help="the frame as xmin,ymin,xmax,ymax in the project CRS; default project.extent of the data-sources.yaml")
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"the report to write; default {DEFAULT_OUT}")
    parser.add_argument("--check", action="store_true", help="exit 1 when a touching pair merges in greyscale")
    args = parser.parse_args(argv)
    if ogr is None:
        print("error: needs osgeo (GDAL's Python): run it with QGIS's Python")
        return 1
    try:
        try:
            T = tokens_io.load(args.tokens)
        except (OSError, ValueError) as error:
            raise ValueError(f"cannot read {args.tokens}: {error}") from None
        if not map_assets.print_settings(T)["greyscale"]:             # imhof skips the check for such a style, so does this
            out = os.path.abspath(args.out)
            with writing(out):
                os.makedirs(os.path.dirname(out), exist_ok=True)
                write_off_report(out, os.path.basename(args.data_sources))
            print(f"wrote {args.out} (check off: print.greyscale is false)")
            print(f"greyscale: check off: print.greyscale is false in {args.tokens}")
            return 0
        try:
            ds = datasources.load(args.data_sources)
        except SystemExit as stop:                                   # load() says "not a data-sources.yaml" this way
            raise ValueError(stop.code) from None
        except (OSError, UnicodeDecodeError) as error:
            raise ValueError(f"cannot read {args.data_sources}: {getattr(error, 'strerror', None) or error}") from None
        except yaml.YAMLError as error:
            raise ValueError(f"{args.data_sources}: not valid YAML: {str(error).splitlines()[0]}") from None
        frame = frame_of(ds, args.extent)
        found, skipped = touching_pairs(ds, os.path.dirname(os.path.abspath(args.data_sources)), T, frame)
        rows, tints = judge(T, ds, found)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"error: {error}")
        return 1
    problems = list(dict.fromkeys(T.errors))
    out = os.path.abspath(args.out)
    try:
        with writing(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            write_report(out, os.path.basename(args.data_sources), frame, rows, tints, skipped, problems)
    except ValueError as error:
        print(f"error: {error}")
        return 1
    merging = [row for row in rows if row["verdict"] == "merge"]
    print(f"wrote {args.out} ({len(rows)} touching pairs, {len(merging)} merge in grey)")
    for row in merging:
        note = "named in touches" if row["declared"] else f'suggestion for imhof: add "touches": ["{short(row["second_symbol"])}"] to {row["first_symbol"]}'
        print(f"greyscale: {row['first']} and {row['second']} merge (luma gap {luma_text(row['gap'])}); {note}")
    for line in [*skipped, *problems]:
        print(f"greyscale: {line}")
    return 1 if args.check and merging else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
