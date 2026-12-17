#!/usr/bin/env python3
"""Read and check a data-sources.yaml (format 1.0): which layers a map draws, where they come from, how they are classed.

Needs: Python 3, PyYAML (QGIS's Python brings it), tokens_io.py next to this file.

    datasources.py data-sources.yaml --tokens design/tokens.json --check
                                       prints one line per error and warning and a summary; exit 0, or 1 on errors

    import datasources
    ds = datasources.load("data-sources.yaml")
    errors, warnings = datasources.validate(ds, tokens_io.load("tokens.json"), root=".")   # root: the folder of the YAML
    datasources.class_rules(layer)     # [("wood", "\"kind\" = 'wood'"), …, ("heath", "ELSE")]

The field contract is in assets/templates/data-sources.yaml (one comment per field). In short: a layer has `id`, `file`,
`layer`, `geometry`, `fields`, `crs`, `licence`, `attribution`, `resampling`, `fetch` (shell text), `prepare` (shell text or a
processing model, `{model: <.model3 relative to the YAML>, parameters: {NAME: value}}`), `floor` (the least number of
features after each of the two steps), optionally `use` (any, private or non-commercial; default any), and either `content`
(one content class of tokens.json) or `classes` (`field`, `map` value → content class, `else` → the visible class for any
other value).

For a Ruby reader: `yaml.safe_load` is `YAML.safe_load`; a tuple (a, b) is a frozen two-element Array; `str | None`
is "a String or nil" (annotations only, nothing is enforced); `for key in KEYS:` is `KEYS.each do |key|`; an
f-string f"{x}" is "#{x}".
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tokens_io  # noqa: E402

try:
    import yaml
except ImportError:   # a Python without PyYAML: say what to run instead of a traceback
    raise SystemExit("datasources.py needs PyYAML: run it with QGIS's Python (qgis_run.py run datasources.py …)")

FORMAT = "1.0"
PROJECT_KEYS = ("name", "crs", "extent", "scale")
LAYER_KEYS = ("id", "file", "layer", "geometry", "fields", "crs", "licence", "attribution", "resampling", "fetch", "prepare")
STEPS = ("fetch", "prepare")        # the data steps; a layer's `floor` has a number for each
FIELD_TYPES = {"String": "QString", "Integer": "Int", "Real": "Double"}   # type → the QMetaType.Type member QGIS knows it by
TEXT_FIELD_TYPES = ("String",)      # the field types whose values are quoted in a QGIS expression; others stay bare
GEOMETRIES = {"polygon": "Polygon", "line": "LineString", "point": "Point"}   # geometry → the type of a QGIS memory layer
RESAMPLINGS = ("nearest", "mode", "bilinear", "cubic", "none")
SCALE = re.compile(r"1:[1-9]\d*")   # "1:25000"; YAML reads an unquoted 1:25 as a number (base 60)
USES = ("any", "private", "non-commercial")   # `use` of a layer: who may see its data outside the map (E11); any is the default
PARAMETER_NAME = re.compile(r"[A-Z][A-Z0-9_]*")   # a parameter of a prepare model: FILTER, SIMPLIFY
RUN_STEPS_PARAMETERS = ("INPUT",)            # run_steps.py sets it for every model; the output's name comes from the model (R17)


def load(path: str) -> dict:
    """The data-sources.yaml at `path` (UTF-8) as a dict; SystemExit when it is not a mapping."""
    with open(path, encoding="utf-8") as f:
        ds = yaml.safe_load(f)
    if not isinstance(ds, dict):
        raise SystemExit(f"{path}: not a data-sources.yaml (a YAML mapping with formatVersion, project and layers)")
    return ds


def blank(value) -> bool:
    """True for a missing, non-string or whitespace-only value."""
    return not (isinstance(value, str) and value.strip())


def is_count(value) -> bool:
    """True for a whole number of 0 or more (a feature count, a floor); False for a bool, a float, text or None."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def content_classes(T: tokens_io.Tokens) -> dict:
    """The `content` object of tokens.json, class id → entry; {} without one."""
    content = tokens_io.ext(T.data).get("content")
    return content if isinstance(content, dict) else {}


def symbol_group(entry, groups: dict):
    """The symbol group (a node of tokens.json) a content class names by its `symbol` alias, or None."""
    alias = entry.get("symbol") if isinstance(entry, dict) else None
    match = tokens_io.ALIAS.match(alias) if isinstance(alias, str) else None
    return groups.get(match.group(1)) if match else None


def label_classes(T: tokens_io.Tokens) -> set:
    """The content classes whose symbol has the form `label`: they draw no symbol, only the labels of their layer."""
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    found = set()
    for name, entry in content_classes(T).items():
        group = symbol_group(entry, groups)
        symbol = tokens_io.ext(group).get("symbol") if group is not None else None
        if isinstance(symbol, dict) and symbol.get("form") == "label":
            found.add(name)
    return found


def layer_use(layer: dict) -> str:
    """The `use` of a layer: any (the default), private or non-commercial."""
    return layer.get("use", "any")


def validate(ds: dict, T: tokens_io.Tokens, root: str | None = None) -> tuple:
    """Check a data-sources.yaml against tokens.json: (errors, warnings), lists of messages. `root` is the folder of the
    YAML; without it the model file of a `prepare` is not looked for.

    Errors: formatVersion other than "1.0"; a missing key of `project` or of a layer (licence and attribution
    included), an extent that is not four numbers, a scale that is not text like 1:25000; neither or both of `content` and
    `classes`; a content class that tokens.json does not know; `classes` without `field`, `map` or `else`; a `fields`
    without the class field or the label field; `fields` that is no mapping; an id that is no file name or is used twice; a field type other than String, Integer, Real; a geometry or resampling
    that is not one of the known words; `labels` without a typography token of tokens.json; a `label` class (it draws no
    symbol) as `content` or as `classes.else` of a layer without `labels`: its features, or the values no class knows,
    would vanish from the map; a content class whose `symbol` names no symbol group of tokens.json; a missing `fetch` or `prepare`;
    a `fetch` that is no text; a `prepare` that is neither text nor a mapping with `model` (a file that exists under `root`)
    and `parameters` (upper-case names other than INPUT, each a text, number or bool; the name of the model's
    output is checked by run_steps.py, which asks qgis_process for it); a `use` other than any,
    private, non-commercial;
    a `floor` that is no mapping or whose `fetch` or `prepare` is not a whole number of 0 or more; a `classes.map` value
    that is a label class on a layer without `labels`.
    Warnings: a layer without `floor`; a content class no layer draws; a `classes.map` key that YAML read as a bool or
    number (no, yes, 007) where the field holds text."""
    errors, warnings = [], []
    version = ds.get("formatVersion")
    if version != FORMAT:
        hint = f'write the string "{version}"' if tokens_io.is_number(version) and str(version) == FORMAT else \
            f"this build reads {FORMAT} only"
        errors.append(f"formatVersion {version!r} is unknown; {hint}")

    project = ds.get("project") if isinstance(ds.get("project"), dict) else {}
    for key in PROJECT_KEYS:
        if project.get(key) is None or project.get(key) == "":
            errors.append(f"project.{key} is required")
    extent = project.get("extent")
    if extent not in (None, "") and not (isinstance(extent, list) and len(extent) == 4 and all(map(tokens_io.is_number, extent))):
        errors.append("project.extent must be [xmin, ymin, xmax, ymax] in the project CRS")
    scale = project.get("scale")
    if scale not in (None, "") and not (isinstance(scale, str) and SCALE.fullmatch(scale.strip())):
        errors.append("project.scale must be text like 1:25000")

    known = content_classes(T)
    labels_only = label_classes(T)
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    for name, entry in known.items():                      # a class without a symbol would drop out of every style, QML or web
        if symbol_group(entry, groups) is None:
            errors.append(f"content class {name!r}: symbol {entry.get('symbol') if isinstance(entry, dict) else None!r} "
                          "names no symbol group of tokens.json")
    layers = ds.get("layers") if isinstance(ds.get("layers"), list) else []
    if not layers:
        errors.append("layers: needs a list with at least one layer")
    used, ids = set(), set()
    for index, layer in enumerate(layers):
        if not isinstance(layer, dict):
            errors.append(f"layers[{index}]: must be a mapping")
            continue
        where = f"layer {layer.get('id') or index}"
        check_layer(layer, where, known, used, errors, warnings, labels_only)
        check_contract_values(layer, where, T, errors)
        check_steps(layer, where, root, errors)
        check_id(layer.get("id"), where, ids, errors)
    for name in known:
        if name not in used:
            warnings.append(f"content class '{name}' is drawn by no layer")
    return errors, warnings


def check_layer(layer: dict, where: str, known: dict, used: set, errors: list, warnings: list, labels_only: set = frozenset()) -> None:
    """The checks for one layer; adds to `errors`, `warnings` and to `used` (the content classes it draws). `labels_only`
    is label_classes(T): classes that need the layer's `labels` to be seen."""
    unlabelled = not layer.get("labels")
    for key in LAYER_KEYS:
        value = layer.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"{where}: {key} is required")
    if "floor" not in layer:
        warnings.append(f"{where}: floor missing (an empty result would pass unnoticed)")
    elif not isinstance(layer["floor"], dict):
        errors.append(f"{where}: floor must be a mapping with fetch and prepare")
    else:                                                   # check_floors.py compares counts with these numbers
        for step in STEPS:
            if not is_count(layer["floor"].get(step)):
                errors.append(f"{where}: floor.{step} must be a whole number, 0 or more")

    classes = layer.get("classes")
    if "content" in layer and classes is not None:
        errors.append(f"{where}: give either content or classes, not both")
    elif "content" not in layer and classes is None:
        errors.append(f"{where}: give content (one class) or classes (a field mapped to classes)")
    if "content" in layer:
        check_class(layer["content"], f"{where}: content", known, used, errors)
        if unlabelled and isinstance(layer["content"], str) and layer["content"] in labels_only:
            errors.append(f"{where}: content {layer['content']!r} is a label class and the layer has no labels: nothing would be drawn")
    if classes is None:
        return
    if not isinstance(classes, dict):
        errors.append(f"{where}: classes must be a mapping with field, map and else")
        return
    fields = layer.get("fields") if isinstance(layer.get("fields"), dict) else {}
    field = classes.get("field")
    if blank(field):
        errors.append(f"{where}: classes.field is required")
    elif field not in fields:
        errors.append(f"{where}: fields lacks '{field}', the field classes works on")
    values = classes.get("map")
    if not isinstance(values, dict) or not values:
        errors.append(f"{where}: classes.map is required (value → content class)")
    else:
        for value, name in values.items():
            check_class(name, f"{where}: classes.map '{value}'", known, used, errors)
            if unlabelled and isinstance(name, str) and name in labels_only:
                errors.append(f"{where}: classes.map '{value}' is a label class and the layer has no labels: "
                              "its features would vanish from the map")
            if not isinstance(value, str) and (isinstance(value, bool) or fields.get(field) in (None, *TEXT_FIELD_TYPES)):
                warnings.append(f"{where}: classes.map key {value} is not text; YAML turns no, yes and 007 into other types: "
                                f'write "{value}" in quotes')
    if blank(classes.get("else")):
        errors.append(f"{where}: classes needs an else (the visible class for unknown values)")
    else:
        check_class(classes["else"], f"{where}: classes.else", known, used, errors)
        if unlabelled and classes["else"] in labels_only:
            errors.append(f"{where}: classes.else {classes['else']!r} is a label class and the layer has no labels: "
                          "values without a class would vanish from the map")


def check_steps(layer: dict, where: str, root: str | None, errors: list) -> None:
    """`fetch` is shell text; `prepare` is shell text or a model mapping (E6); `use` is one of USES. A missing step is
    reported by the required keys."""
    if layer_use(layer) not in USES:
        errors.append(f"{where}: use {layer['use']!r} is unknown; use {', '.join(USES[:-1])} or {USES[-1]}")
    if layer.get("fetch") is not None and not isinstance(layer["fetch"], str):
        errors.append(f"{where}: fetch must be shell text")
    prepare = layer.get("prepare")
    if prepare is None or isinstance(prepare, str):
        return
    if not isinstance(prepare, dict):
        errors.append(f"{where}: prepare must be shell text or a mapping with model and parameters")
        return
    model = prepare.get("model")
    if blank(model):
        errors.append(f"{where}: prepare needs a model (the path of a .model3)")
    elif root is not None and not os.path.isfile(os.path.join(root, model)):
        errors.append(f"{where}: prepare model {model!r} does not exist (the path is relative to the folder of data-sources.yaml)")
    parameters = prepare.get("parameters")
    if parameters is None:                                            # `parameters:` left empty, or left out
        parameters = {}
    if not isinstance(parameters, dict):
        errors.append(f"{where}: prepare parameters must be a mapping (NAME: value)")
        return
    for name, value in parameters.items():
        if name in RUN_STEPS_PARAMETERS:
            errors.append(f"{where}: prepare parameter {name} is set by run_steps.py; leave it out")
        elif not (isinstance(name, str) and PARAMETER_NAME.fullmatch(name)):
            errors.append(f"{where}: prepare parameter {name!r} must be an upper-case name like FILTER")
        elif not isinstance(value, (str, int, float)):                # bool is an int
            errors.append(f"{where}: prepare parameter {name} must be text, a number or true/false")


def check_id(layer_id, where: str, ids: set, errors: list) -> None:
    """The id of a layer names its style file (styles/<id>.qml): letters, digits, - and _, and no other layer's."""
    if not isinstance(layer_id, str) or not layer_id:
        return                                              # a missing id is reported by the required keys
    if not re.fullmatch(r"[A-Za-z0-9_-]+", layer_id):
        errors.append(f"{where}: id may hold only letters, digits, - and _ (the styles are written to a file of that name)")
    elif layer_id in ids:
        errors.append(f"{where}: id {layer_id!r} is used by two layers")
    ids.add(layer_id)


def check_contract_values(layer: dict, where: str, T: tokens_io.Tokens, errors: list) -> None:
    """The values of a layer's fields, geometry, resampling and labels: the words the contract allows, and the label
    source (a field of the layer and a typography token)."""
    fields = layer.get("fields")
    if fields is not None and not isinstance(fields, dict):
        errors.append(f"{where}: fields must be a mapping of name → type (String, Integer or Real)")
    if isinstance(fields, dict):
        for name, kind in fields.items():
            if kind not in FIELD_TYPES:
                types = tuple(FIELD_TYPES)
                errors.append(f"{where}: fields.{name} has type {kind!r}; use {', '.join(types[:-1])} or {types[-1]}")
    for key, allowed in (("geometry", GEOMETRIES), ("resampling", RESAMPLINGS)):
        value = layer.get(key)
        if value is not None and not blank(value) and value not in allowed:
            words = tuple(allowed)
            errors.append(f"{where}: {key} {value!r} is unknown; use {', '.join(words[:-1])} or {words[-1]}")
    labels = layer.get("labels")
    if labels is None:
        return
    if not isinstance(labels, dict):
        errors.append(f"{where}: labels must be a mapping with field and typography")
        return
    field = labels.get("field")
    if blank(field):
        errors.append(f"{where}: labels.field is required")
    elif not isinstance(fields, dict) or field not in fields:
        errors.append(f"{where}: fields lacks '{field}', the field labels shows")
    path = labels.get("typography")
    if blank(path):
        errors.append(f"{where}: labels.typography is required")
    elif T.flat.get(path, {}).get("$type") != "typography":
        errors.append(f"{where}: labels.typography {path!r} is no typography token")


def check_class(name, where: str, known: dict, used: set, errors: list) -> None:
    """A content class named in a layer: it must be one of tokens.json. `where` reads "layer x: content"."""
    if isinstance(name, str) and name in known:
        used.add(name)
    else:
        errors.append(f"{where} names unknown content class {name!r}")


def quote(name: str) -> str:
    """A field name in a QGIS expression: "name", with a quote doubled."""
    return '"' + name.replace('"', '""') + '"'


def literal(value, field_type: str) -> str:
    """A value in a QGIS expression: 'text' (quote doubled) for a text field, bare for a number field."""
    if field_type in TEXT_FIELD_TYPES:
        return "'" + str(value).replace("'", "''") + "'"
    return str(value)


def class_conditions(layer: dict) -> list:
    """What a layer is classed by, in the order of the file, the else class last: [(content class, kind, field, value)].

    kind "equals": the features whose `field` is `value` (text for a text field, else the number as YAML read it). kind "else":
    every other feature, `value` None. kind "all": a layer with `content` has one class that draws everything, field and
    value None. QML (class_rules) and MapLibre (web_style) both make their filters from this list."""
    if "content" in layer:
        return [(layer["content"], "all", None, None)]
    classes = layer["classes"]
    field = classes["field"]
    field_type = (layer.get("fields") or {}).get(field, "String")
    conditions = [(name, "equals", field, str(value) if field_type in TEXT_FIELD_TYPES else value)
                  for value, name in classes["map"].items()]
    return conditions + [(classes["else"], "else", field, None)]


def class_rules(layer: dict) -> list:
    """The rules a layer is drawn by: [(content class, QGIS expression)], the else rule last as (class, "ELSE").

    A layer with `classes` gets one rule per mapped value, `"kind" = 'wood'`, in the order of the file. A layer with
    `content` has one rule, (class, "TRUE")."""
    field_type = lambda field: (layer.get("fields") or {}).get(field, "String")      # noqa: E731
    expression = {"all": lambda *_: "TRUE", "else": lambda *_: "ELSE",
                  "equals": lambda field, value: f"{quote(field)} = {literal(value, field_type(field))}"}
    return [(name, expression[kind](field, value)) for name, kind, field, value in class_conditions(layer)]


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Check a data-sources.yaml (format 1.0) against tokens.json.")
    parser.add_argument("data_sources", help="data-sources.yaml")
    parser.add_argument("--tokens", required=True, help="tokens.json (format 1.0): its `content` names the classes")
    parser.add_argument("--check", action="store_true", help="print errors and warnings; exit 1 on errors")
    args = parser.parse_args(argv)
    if not args.check:
        parser.error("nothing to do: pass --check")
    ds = load(args.data_sources)
    T = tokens_io.load(args.tokens)
    errors, warnings = validate(ds, T, root=os.path.dirname(os.path.abspath(args.data_sources)))
    errors = T.errors + errors
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    layers = ds.get("layers") if isinstance(ds.get("layers"), list) else []
    print(f"{args.data_sources} — {len(layers)} layers, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
