#!/usr/bin/env python3
"""Generate every target from the one source: tokens.json (DTCG 2025.10).

Needs: Python 3, numpy.

    python3 build_tokens.py tokens.json --out build/ [--check]

tokens.json is the single source of a map style (format: references/tokens-format.md). This script
never writes to it. It writes:

  tokens.css            custom properties: --palette-*, --role-* (aliases via var()), --size-* with
                        their print unit, --font-*
  palette.gpl           GIMP/Inkscape/QGIS palette (palette.* only, name = token + status)
  qgis-symbols.xml      QGIS style library (<qgis_style version="2">, <Option> format, MM units),
                        one symbol per entry under "symbol"
  maplibre-colors.json  flat table "{role.map.water}" → hex for style templates with placeholders
  tokens.typ            Typst dictionaries `palette` and `role`
  report.md             contrast of every text role, unused palette tones, provenance tally,
                        tailoring decisions (source → design system), the contract (products, content, print),
                        the greyscale check, assumptions, problems

The group "source" holds what the original map has (measured, never changed by tailoring). It is
checked and reported, but no output is generated from it: outputs are the design system only.

The group "restored" (restored.palette.*, written by restore_colors.py) holds the presumed original
state of faded tones. Like "source" it is checked and reported (## Restored palette) but no output is
generated from it, and it needs no tailoring decision. A design tone may alias it ("{restored.palette.x}").

--check  exit with status 1 on: a text role below its contrast, a missing or unknown status, a hex
         that disagrees with its OKLCH components, an alias that does not resolve, a source element
         without a tailoring decision, a malformed decision, a restored tone without `from` (an existing
         source.palette.*) or without evidence.method, or a malformed `map` (geometry surveyed|schematic,
         schematic needs a distortion text). Both `restored` and `map` are optional.

The greyscale check (unless print.greyscale is false) reads every area as its fill mixed with the ground: a tint with
meaning must have Rec. 709 luma <= 0.88, and two areas named in a symbol's `touches` must differ by 0.05 or have a hatch,
a pattern or a contrasting outline (a requirement from 1.0, a warning before). Lines alike in tone, dash and width only
get a hint (references/tokens-format.md, *Greyscale check*).

A `pattern` layer needs its tile (an SVG beside tokens.json) and `spacing` >= `size`; a `special` symbol needs `svg` and
`size`. Both are drawn by build_specimens.py. qgis-symbols.xml leaves a pattern layer out with a warning (only its `ground`
is written) and holds no special symbol: kartengestaltung builds them.

The format version is `$extensions["de.sternprodukt"].formatVersion`: "1.0", or missing for a 0.x file. Anything
else is an error. A requirement new in 1.0 is an error in a 1.0 file and a warning "(required from format 1.0)" in a
0.x file, so an old file still passes --check (see references/tokens-format.md, *Changes from 0.x*).

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an
f-string f"{x}" is "#{x}", and `def f(x: str) -> int:` only annotates types (nothing is enforced).
"""
import argparse
import itertools
import json
import os
import re
import sys
from xml.sax.saxutils import quoteattr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import (normalise_hex, oklch_to_hex, hex_to_oklch, contrast, oklch_to_oklab, delta_e_ok,  # noqa: E402
                        hex_to_rgb, rgb_to_hex, luma)

EXT = "de.sternprodukt"
STATUS = ("measured", "derived", "assumed", "adopted")
DECISIONS = ("keep", "adapt", "drop", "add")
DECIDED_BY = ("user", "assumption")
ALIAS = re.compile(r"^\{([^{}]+)\}$")
SOURCE = "source"
RESTORED = "restored"
GEOMETRIES = ("surveyed", "schematic")
FORMAT_VERSIONS = ("1.0",)
LEGACY = "0.x"     # a file without formatVersion
FORMS = ("line", "area", "point", "special", "label")
# Keys of a symbol layer by kind. The "tick" object of `ticks` has its own required keys (TICK_KEYS).
LAYER_KEYS = {
    "line": {"required": ("width", "color"), "optional": ("dash", "cap", "join", "offset", "opacity")},
    "casing": {"required": ("width", "color"), "optional": ()},
    "fill": {"required": ("color",), "optional": ("outline", "outlineWidth", "opacity")},
    "hatch": {"required": ("color",), "optional": ("angle", "spacing", "width")},
    "marker": {"required": ("size", "color"),
               "optional": ("shape", "outline", "outlineWidth", "label", "labelColor", "labelSize", "labelFont")},
    "ticks": {"required": ("interval", "tick"), "optional": ()},
    # a repeated SVG mark: `tile` relative to tokens.json, `size` of one mark and `spacing` centre to centre (mm),
    # `density` {"1:n": spacing in mm} for other scales. The drawing is the specimens'; QGIS and MapLibre follow in kartengestaltung.
    "pattern": {"required": ("tile", "color", "size", "spacing"), "optional": ("ground", "angle", "density")},
}
TICK_KEYS = ("length", "width", "color")
# What a width step measures: the stroke itself, or the clearance on each side of a line (a casing).
WIDTH_MEANINGS = ("stroke", "clearance-per-side")
WIDTH_SLOTS = {"line": ("width",), "casing": ("width",), "hatch": ("width",), "fill": ("outlineWidth",),
               "marker": ("outlineWidth",), "ticks": ("tick.width",), "pattern": ()}
GROUP_STYLES = ("geometric", "pictogram", "code-in-shape", "source-language", "pattern")
MEDIA = ("print", "screen")
PAPERS = ("unprinted", "printed")
ZOOM_MIN_KEYS = ("line", "point", "text")
RELIEF_KINDS = ("hillshade", "contours", "hachures", "tints", "none")
DRAWN_FORMS = ("line", "area", "point")   # the forms a QGIS style is generated for
LUMA_TINT_MAX = 0.88    # a tint that carries meaning must not be lighter (office print drops it)
LUMA_STEP_MIN = 0.05    # two touching areas must differ by at least this much in luma
FORM_FEATURES = ("hatch", "pattern")   # layer kinds that tell an area apart by form, not by tone
EXTENSIONS_PATH = "$extensions."   # a tailoring path that starts here points into the root extension


# ---------------------------------------------------------------- reading the token tree

def ext(node: dict) -> dict:
    """The de.sternprodukt extension of a node, or an empty dict."""
    extensions = node.get("$extensions") or {}
    return extensions.get(EXT, {})


def format_version(T: "Tokens") -> str:
    """The file's format: "1.0", or LEGACY when formatVersion is missing. An unknown value is an error (and LEGACY)."""
    version = ext(T.data).get("formatVersion")
    if version is None:
        return LEGACY
    if version in FORMAT_VERSIONS:
        return version
    if is_number(version) and str(version) in FORMAT_VERSIONS:
        hint = f'write the string "{version}"'                 # "formatVersion": 1.0, the likeliest slip
    else:
        hint = f"this build knows {', '.join(FORMAT_VERSIONS)} (or none for a 0.x file)"
    T.errors.append(f"formatVersion {version!r} is unknown; {hint}")
    return LEGACY


def require(T: "Tokens", ok: bool, message: str) -> None:
    """A requirement new in format 1.0: an error in a 1.0 file, a migration warning in a 0.x file."""
    if ok:
        return
    if T.strict:
        T.errors.append(message)
    else:
        T.warnings.append(f"{message} (required from format 1.0)")


def walk(node: dict, path: tuple = ()):
    """Yield (path, token) for every leaf token, i.e. every dict that has a $value."""
    for key, child in node.items():
        if key.startswith("$") or not isinstance(child, dict):
            continue
        if "$value" in child:
            yield path + (key,), child
        else:
            yield from walk(child, path + (key,))


def groups_with(node: dict, key: str, path: tuple = (), include_source: bool = False):
    """Yield (path, group) for groups whose extension holds `key` (e.g. "symbol").

    Groups under "source" are skipped unless include_source is True.
    """
    for name, child in node.items():
        if name.startswith("$") or not isinstance(child, dict) or "$value" in child:
            continue
        if not include_source and not path and name == SOURCE:
            continue
        if key in ext(child):
            yield path + (name,), child
        yield from groups_with(child, key, path + (name,), include_source)


def colour_hex(value) -> str:
    """Hex of a colour $value: a hex string or a DTCG colour object. ValueError for a bad hex or alpha < ff."""
    if isinstance(value, str):
        return normalise_hex(value)
    if value.get("hex"):
        return normalise_hex(value["hex"])
    if value.get("colorSpace") == "oklch":
        return oklch_to_hex(value["components"])
    raise SystemExit(f"colour without hex and not oklch: {value}")


def css_name(path: str) -> str:
    """'role.map.water' → 'role-map-water'."""
    name = path.lower().replace(".", "-")
    return re.sub(r"[^a-z0-9-]+", "-", name).strip("-")


class Tokens:
    """The whole token file, flattened to {"role.map.water": token}, with alias resolution."""

    def __init__(self, data: dict):
        self.data = data
        self.flat = {}
        for path, token in walk(data):
            self.flat[".".join(path)] = token
        self.errors = []
        self.warnings = []
        self.strict = False   # True from format 1.0 on: a missing 1.0 requirement is an error, not a warning
        self.base_dir = ""    # the folder of tokens.json: the tile and svg paths of symbols are relative to it

    def of_type(self, prefix: str, token_type: str) -> dict:
        """All tokens under `prefix` (e.g. "palette.") with the given $type."""
        found = {}
        for path, token in self.flat.items():
            if path.startswith(prefix) and token.get("$type") == token_type:
                found[path] = token
        return found

    def design(self, token_type: str) -> dict:
        """All tokens of a type outside the "source" and "restored" groups."""
        found = {}
        for path, token in self.flat.items():
            if not path.startswith((SOURCE + ".", RESTORED + ".")) and token.get("$type") == token_type:
                found[path] = token
        return found

    def resolve(self, ref: str, depth: int = 0):
        """'{role.map.water}' or 'role.map.water' → (palette path, hex). Follows alias chains."""
        match = ALIAS.match(ref)
        name = match.group(1) if match else ref
        if depth > 16 or name not in self.flat:
            self.errors.append(f"alias does not resolve: {ref}")
            return None, "#ff00ff"
        token = self.flat[name]
        value = token["$value"]
        if isinstance(value, str) and ALIAS.match(value):
            return self.resolve(value, depth + 1)
        if token.get("$type") != "color":
            self.errors.append(f"{name} is not a colour")
            return None, "#ff00ff"
        try:
            return name, colour_hex(value)
        except ValueError as e:
            self.errors.append(f"{name}: {e}")
            return None, "#ff00ff"

    def chain(self, ref: str) -> list:
        """Every token path an alias passes through: '{role.a}' → ['role.a', 'palette.x', 'source.palette.x']."""
        paths = []
        match = ALIAS.match(ref)
        name = match.group(1) if match else ref
        while name in self.flat and name not in paths:
            paths.append(name)
            value = self.flat[name]["$value"]
            match = ALIAS.match(value) if isinstance(value, str) else None
            if not match:
                break
            name = match.group(1)
        return paths

    def number(self, value, unit: str = "mm") -> float:
        """A size in a symbol layer: a plain number, or an alias to a number token ('{size.stroke.thin}').

        The alias is followed to its number; a target in another unit than `unit` is an error.
        """
        if isinstance(value, (int, float)):
            return value
        match = ALIAS.match(value) if isinstance(value, str) else None
        if match and match.group(1) in self.flat:
            token = self.flat[match.group(1)]
            target = token["$value"]
            if isinstance(target, str):
                return self.number(target, unit)
            if token.get("$type") == "number":
                if ext(token).get("unit", unit) != unit:
                    self.errors.append(f"{value} is in {ext(token).get('unit')}, expected {unit}")
                return target
        self.errors.append(f"not a number or a number alias: {value}")
        return 0

    def print_size(self, value) -> str:
        """A type size: '6.5pt' as given, or an alias to a pt number token → '6.5pt'."""
        if isinstance(value, str) and ALIAS.match(value):
            return f"{self.number(value, 'pt')}pt"
        return value or ""

    def has_path(self, path: str) -> bool:
        """True if `path` names a token, a group, or (`$extensions.relief.thematic`) a rule in the root extension."""
        node = self.data
        parts = path.split(".")
        if path.startswith(EXTENSIONS_PATH):
            node, parts = ext(self.data), parts[1:]
        for part in parts:
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        return True


# ---------------------------------------------------------------- checks

def check_palette(T: Tokens, palette: dict, where: str) -> dict:
    """Status and hex/OKLCH agreement of palette tones. Returns {path: hex}."""
    hexes = {}
    for path, token in palette.items():
        status = ext(token).get("status")
        if status not in STATUS:
            T.errors.append(f"{path}: status missing or unknown ({status}); one of {STATUS}")
        value = token["$value"]
        if isinstance(value, str) and ALIAS.match(value):   # a tone kept from the source: {source.palette.x}
            hexes[path] = T.resolve(value)[1]
            continue
        try:
            hexes[path] = colour_hex(value)
        except ValueError as e:
            T.errors.append(f"{where}{path}: {e}")
            hexes[path] = "#ff00ff"
            continue
        if isinstance(value, dict) and value.get("hex") and value.get("colorSpace") == "oklch":
            from_components = oklch_to_oklab(value["components"])
            from_hex = oklch_to_oklab(hex_to_oklch(hexes[path]))
            distance = delta_e_ok(from_components, from_hex)
            if distance > 0.01:
                T.errors.append(f"{where}{path}: hex {value['hex']} disagrees with its OKLCH components (ΔE_OK {distance:.3f})")
    return hexes


def check_restored(T: Tokens) -> list:
    """Check restored.palette.*; returns rows (source path, measured hex, restored hex) for the report.

    Each tone must pass the palette checks (status, hex against OKLCH), name an existing
    source.palette.* in `from` and state its method in evidence.method."""
    tones = T.of_type(RESTORED + ".palette.", "color")
    hexes = check_palette(T, tones, "")
    rows = []
    for path, token in tones.items():
        origin = ext(token).get("from")
        match = ALIAS.match(origin) if isinstance(origin, str) else None
        source = match.group(1) if match else None
        if not source:
            T.errors.append(f"{path}: 'from' missing — name the measured tone it restores, e.g. {{source.palette.x}}")
        elif not source.startswith(SOURCE + ".palette.") or source not in T.flat:
            T.errors.append(f"{path}: 'from' {origin} names no existing source.palette.* tone")
        else:
            rows.append((source, T.resolve(source)[1], hexes[path]))
        evidence = ext(token).get("evidence")
        if not (isinstance(evidence, dict) and evidence.get("method")):
            T.errors.append(f"{path}: evidence.method missing — say how the original state was restored")
    return rows


def check_map(T: Tokens) -> None:
    """The optional map extension: geometry is surveyed or schematic; schematic says how it is distorted.

    A map object without geometry (files before 0.8 recorded only map.scale or map.projection) is a warning,
    not an error; a geometry with another value is an error. scale and projection are allowed keys."""
    map_ = ext(T.data).get("map")
    if map_ is None:
        return
    if not isinstance(map_, dict):
        T.errors.append("map: must be an object with 'geometry'")
        return
    if "geometry" not in map_:
        T.warnings.append(f"map.geometry missing — add surveyed or schematic (one of {GEOMETRIES})")
        return
    geometry = map_.get("geometry")
    if geometry not in GEOMETRIES:
        T.errors.append(f"map.geometry: {geometry!r} is not one of {GEOMETRIES}")
    elif geometry == "schematic":
        distortion = map_.get("distortion")
        if not (isinstance(distortion, str) and distortion.strip()):
            T.errors.append("map.distortion: a schematic map needs a distortion text (what is not to scale or not true)")


def slot_value(layer: dict, slot: str):
    """The value of a width slot; "tick.width" reaches into the tick object."""
    node = layer
    for part in slot.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


def missing_keys(layer: dict) -> list:
    """The required keys a layer lacks, tick keys as "tick.length"; [] for an unknown kind."""
    spec = LAYER_KEYS.get(layer.get("kind", "line"))
    if not spec:
        return []
    missing = [key for key in spec["required"] if key not in layer]
    if "tick" in spec["required"] and "tick" in layer:
        tick = layer["tick"] if isinstance(layer["tick"], dict) else {}
        missing += [f"tick.{key}" for key in TICK_KEYS if key not in tick]
    return missing


def check_width_meaning(T: Tokens, where: str, kind: str, slot: str, value) -> None:
    """A width given as an alias must lead to a step that says what it measures, and the layer kind must fit it.

    A casing is drawn per side, so its step must be a clearance; every other width is the stroke itself.
    A plain number needs no meaning: the layer kind gives it."""
    match = ALIAS.match(value) if isinstance(value, str) else None
    if not match or match.group(1) not in T.flat:
        return
    expected = "clearance-per-side" if kind == "casing" else "stroke"
    label = f"{kind} {slot.split('.')[-1]}"
    meanings = [ext(T.flat[path]).get("widthMeaning") for path in T.chain(value)]
    meaning = next((m for m in meanings if m is not None), None)
    if meaning is None:
        require(T, False, f"{where}: {label} {value} needs a widthMeaning on its step (one of {WIDTH_MEANINGS})")
    elif meaning not in WIDTH_MEANINGS:
        T.errors.append(f"{where}: widthMeaning {meaning!r} of {value} is not one of {WIDTH_MEANINGS}")
    elif meaning != expected:
        T.errors.append(f"{where}: {label} needs a {expected} step, {value} is {meaning}")


def check_symbols(T: Tokens, symbols: list) -> None:
    """The symbol catalogue: form, group and order, the keys of every layer, the meaning of its widths.

    A wrong form, an unknown layer kind or a missing layer key is an error in every format; group, order and
    widthMeaning are required from format 1.0 on. `symbols` is the list of (path, group) from groups_with."""
    orders = {}   # group name → {order: symbol id}
    for path, group in symbols:
        where = ".".join(path)
        symbol = ext(group)["symbol"]
        if not isinstance(symbol, dict):
            T.errors.append(f"{where}: symbol must be an object with form and layers")
            continue
        if symbol.get("form") not in FORMS:
            T.errors.append(f"{where}: form {symbol.get('form')!r} is not one of {FORMS}")
        if symbol.get("form") == "special":
            check_special(T, where, path[-1], symbol)
        name, order = symbol.get("group"), symbol.get("order")
        good_group = isinstance(name, str) and name.strip() != ""
        good_order = isinstance(order, (int, float)) and not isinstance(order, bool)
        require(T, good_group and good_order,
                f"{where}: group and order needed (group: legend group name, order: a number, the position in the catalogue)")
        if good_group and good_order:
            first = orders.setdefault(name, {}).setdefault(order, where)
            if first != where:
                T.warnings.append(f"{where} and {first} share order {order} in group {name!r}")
        layers = symbol.get("layers", [])
        if not isinstance(layers, list):
            T.errors.append(f"{where}: layers must be a list")
            continue
        for layer in layers:
            kind = layer.get("kind", "line") if isinstance(layer, dict) else None
            if kind not in LAYER_KEYS:
                T.errors.append(f"{where}: unknown layer kind {kind}")
                continue
            for key in missing_keys(layer):
                T.errors.append(f"{where}: {kind} layer needs {key}")
            known = LAYER_KEYS[kind]["required"] + LAYER_KEYS[kind]["optional"] + ("kind",)
            for key in layer:
                if key not in known:
                    T.warnings.append(f"{where}: {kind} layer has unknown key {key}")
            for slot in WIDTH_SLOTS[kind]:
                check_width_meaning(T, where, kind, slot, slot_value(layer, slot))
            if kind == "pattern":
                check_pattern(T, where, layer)


def special_file(symbol: dict, symbol_id: str, base_dir: str):
    """The SVG a `special` symbol is drawn from, as written in the file, or None.

    Its `svg`; without one (a 0.x file) `symbols/<id>.svg` beside tokens.json, if that exists."""
    svg = symbol.get("svg")
    if svg is not None:
        return svg if isinstance(svg, str) and svg.strip() else None
    fallback = f"symbols/{symbol_id}.svg"
    return fallback if os.path.isfile(os.path.join(base_dir, fallback)) else None


def check_special(T: Tokens, where: str, symbol_id: str, symbol: dict) -> None:
    """A `special` symbol (scale bar, north arrow, a mark drawn once): its svg and its size in mm.

    svg and size are required from format 1.0; an svg that is given but not there is an error in every format."""
    svg = symbol.get("svg")
    if svg is None:
        require(T, False, f"{where}: special symbol needs svg (a path relative to tokens.json; symbols/{symbol_id}.svg "
                          "is used while it exists)")
    elif not non_empty(svg):
        T.errors.append(f"{where}: svg must be a path relative to tokens.json")
    elif not os.path.isfile(os.path.join(T.base_dir, svg)):
        T.errors.append(f"{where}: svg not found: {svg}")
    size = symbol.get("size")
    require(T, is_number(size) or isinstance(size, str) and bool(ALIAS.match(size)),
            f"{where}: special symbol needs size (mm, a number or a size step)")
    if size is not None:
        T.number(size)
    for key in ("color", "outline"):
        if isinstance(symbol.get(key), str):
            T.resolve(symbol[key])


def check_pattern(T: Tokens, where: str, layer: dict) -> None:
    """A `pattern` layer: its tile must exist, its colours resolve, and its marks must not overlap.

    Marks overlap when `spacing` (centre to centre) is smaller than `size`; the same holds for every `density` entry."""
    tile = layer.get("tile")
    if "tile" in layer and not non_empty(tile):
        T.errors.append(f"{where}: pattern tile must be a path relative to tokens.json")
    elif "tile" in layer and not os.path.isfile(os.path.join(T.base_dir, tile)):
        T.errors.append(f"{where}: pattern tile not found: {tile}")
    for key in ("color", "ground"):
        if isinstance(layer.get(key), str):
            T.resolve(layer[key])
    if "size" not in layer:
        return
    size = T.number(layer["size"])
    if "spacing" in layer:
        spacing = T.number(layer["spacing"])
        if spacing < size:
            T.errors.append(f"{where}: pattern marks overlap (spacing {spacing:g} mm < size {size:g} mm)")
    density = layer.get("density")
    if density is None:
        return
    if not isinstance(density, dict):
        T.errors.append(f"{where}: pattern density must be an object, \"1:n\" → spacing in mm")
        return
    for scale, spacing in density.items():
        if not (re.fullmatch(r"1:\d+", str(scale)) and is_number(spacing)):
            T.errors.append(f"{where}: pattern density entry {scale!r}: {spacing!r} must be \"1:n\" → spacing in mm")
        elif spacing < size:
            T.errors.append(f"{where}: pattern marks overlap at {scale} (spacing {spacing:g} mm < size {size:g} mm)")


def check_extension_rules(T: Tokens, symbols: list) -> None:
    """The rules under the root extension: a style per legend group and the relief per sheet type.

    Errors in every format: a style or relief kind outside its list. A legend group without a symbol is a warning.
    `symbols` is the list of (path, group) from groups_with."""
    meta = ext(T.data)
    groups = {ext(group)["symbol"]["group"] for _path, group in symbols
              if isinstance(ext(group)["symbol"], dict) and isinstance(ext(group)["symbol"].get("group"), str)}
    legend_groups = meta.get("legendGroups", {})
    for name, rule in legend_groups.items() if isinstance(legend_groups, dict) else []:
        style = rule.get("style") if isinstance(rule, dict) else None
        if style is not None and style not in GROUP_STYLES:
            T.errors.append(f"legendGroups.{name}.style {style!r} is not one of {GROUP_STYLES}")
        if name not in groups:
            T.warnings.append(f"legendGroups.{name} has no symbol in that group")
    relief = meta.get("relief", {})
    for sheet, rule in relief.items() if isinstance(relief, dict) else []:
        kind = rule.get("kind") if isinstance(rule, dict) else None
        if kind not in RELIEF_KINDS:
            T.errors.append(f"relief.{sheet}.kind {kind!r} is not one of {RELIEF_KINDS}")


def is_number(value) -> bool:
    """True for an int or float; a bool is not a number here (JSON true is not a width)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def non_empty(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_brief(T: Tokens) -> None:
    """tailoring.brief.products: what the style is for. Required from format 1.0.

    Every product needs name, medium (print or screen) and tool, an error in every format. A product without
    format, scale or extent is a warning: kartengestaltung asks for them when it builds the map."""
    tailoring = ext(T.data).get("tailoring")
    brief = tailoring.get("brief") if isinstance(tailoring, dict) else None
    products = brief.get("products") if isinstance(brief, dict) else None
    require(T, isinstance(products, list) and len(products) > 0,
            "tailoring.brief.products needed (a list: one object per product with name, medium, tool, "
            "and format, scale, extent)")
    if not isinstance(products, list):
        return
    for index, product in enumerate(products):
        where = f"tailoring.brief.products[{index}]"
        if not isinstance(product, dict):
            T.errors.append(f"{where}: a product must be an object with name, medium and tool")
            continue
        if not non_empty(product.get("name")):
            T.errors.append(f"{where}: name must be a non-empty string")
        else:
            where = f"tailoring.brief.products[{product['name']}]"
        if product.get("medium") not in MEDIA:
            T.errors.append(f"{where}: medium {product.get('medium')!r} is not one of {MEDIA}")
        if not non_empty(product.get("tool")):
            T.errors.append(f"{where}: tool must be a non-empty string (QGIS, MapLibre, Typst …)")
        missing = [key for key in ("format", "scale", "extent") if not non_empty(product.get(key))]
        if missing:
            T.warnings.append(f"{where}: {', '.join(missing)} missing — kartengestaltung asks for it")


def symbol_objects(symbols: list, forms: tuple = None) -> list:
    """(id, symbol object) for every symbol group whose symbol is an object, id like "symbol.track".

    Only those of the given forms, if any. `symbols` is the list of (path, group) from groups_with."""
    found = []
    for path, group in symbols:
        symbol = ext(group)["symbol"]
        if isinstance(symbol, dict) and (forms is None or symbol.get("form") in forms):
            found.append((".".join(path), symbol))
    return found


def check_content(T: Tokens, symbols: list) -> None:
    """The optional content classes: what the map shows, each with its symbol, label and legend text.

    `content` in the root extension maps a class id to {label, symbol: "{symbol.<id>}", legend, data?}.
    A symbol that points at no symbol group, a missing or empty label or legend, a `data` that is not a string:
    errors in every format. No `content` at all, with drawn symbols in the catalogue, is a warning."""
    content = ext(T.data).get("content")
    if content is None:
        if symbol_objects(symbols, DRAWN_FORMS):
            T.warnings.append("content missing — name the content classes the maps show, each with label, symbol and legend "
                              "(tokens-format.md, Content classes)")
        return
    if not isinstance(content, dict):
        T.errors.append("content: must be an object, class id → {label, symbol, legend}")
        return
    known = {".".join(path) for path, _group in symbols}
    for name, entry in content.items():
        where = f"content.{name}"
        if not isinstance(entry, dict):
            T.errors.append(f"{where}: must be an object with label, symbol and legend")
            continue
        for key in ("label", "legend"):
            if not non_empty(entry.get(key)):
                T.errors.append(f"{where}: {key} must be a non-empty string")
        match = ALIAS.match(entry["symbol"]) if isinstance(entry.get("symbol"), str) else None
        if not (match and match.group(1) in known):
            T.errors.append(f"{where}: symbol {entry.get('symbol')!r} points at no symbol group (write \"{{symbol.<id>}}\")")
        if "data" in entry and not non_empty(entry["data"]):
            T.errors.append(f"{where}: data must be a non-empty string (a hint in words, not a source)")


def print_settings(T: Tokens) -> dict:
    """The optional print object, with its defaults: {"paper", "ground_hex", "greyscale"}.

    paper: unprinted (the paper is the ground) or printed (the ground is an ink tone). ground: a colour alias,
    default {role.surface.ground} if that role exists, else None. greyscale: whether the style must read in grey
    (default True). An unknown paper, a ground that does not resolve or a greyscale that is no bool is an error."""
    given = ext(T.data).get("print")
    if given is None:
        given = {}
    if not isinstance(given, dict):
        T.errors.append("print: must be an object with paper, ground and greyscale")
        given = {}
    paper = given.get("paper", "unprinted")
    if paper not in PAPERS:
        T.errors.append(f"print.paper: {paper!r} is not one of {PAPERS}")
        paper = "unprinted"
    ground = given.get("ground")
    if ground is None and "role.surface.ground" in T.flat:
        ground = "{role.surface.ground}"
    ground_hex = None
    if ground is not None:
        if isinstance(ground, str) and ALIAS.match(ground):
            path, found = T.resolve(ground)
            ground_hex = found if path else None
        else:
            T.errors.append(f"print.ground: {ground!r} is not a colour alias such as {{role.surface.ground}}")
    greyscale = given.get("greyscale", True)
    if not isinstance(greyscale, bool):
        T.errors.append(f"print.greyscale: {greyscale!r} must be true or false")
        greyscale = True
    return {"paper": paper, "ground_hex": ground_hex, "greyscale": greyscale}


def check_screen(T: Tokens) -> None:
    """The optional screen zoom rule, screen.zoom: how sizes grow with the zoom level.

    {reference: zoom 0–24 at which the print sizes hold, pxPerMm: px per mm there, perZoom: factor per zoom step,
    minPx: {line, point, text: the least size in px}}. A wrong type is an error. MapLibre sizes are built later."""
    screen = ext(T.data).get("screen")
    if screen is None:
        return
    zoom = screen.get("zoom") if isinstance(screen, dict) else None
    if not isinstance(screen, dict):
        T.errors.append("screen: must be an object with zoom")
        return
    if zoom is None:
        return
    if not isinstance(zoom, dict):
        T.errors.append("screen.zoom: must be an object with reference, pxPerMm, perZoom and minPx")
        return
    reference = zoom.get("reference")
    if not (is_number(reference) and 0 <= reference <= 24):
        T.errors.append(f"screen.zoom.reference: {reference!r} must be a zoom level from 0 to 24")
    for key in ("pxPerMm", "perZoom"):
        if not (is_number(zoom.get(key)) and zoom[key] > 0):
            T.errors.append(f"screen.zoom.{key}: {zoom.get(key)!r} must be a number above 0")
    min_px = zoom.get("minPx")
    if min_px is None:
        return
    if not isinstance(min_px, dict):
        T.errors.append(f"screen.zoom.minPx: must be an object with {', '.join(ZOOM_MIN_KEYS)}")
        return
    for key, value in min_px.items():
        if key not in ZOOM_MIN_KEYS:
            T.warnings.append(f"screen.zoom.minPx: unknown key {key} (one of {ZOOM_MIN_KEYS})")
        if not (is_number(value) and value > 0):
            T.errors.append(f"screen.zoom.minPx.{key}: {value!r} must be a number above 0")


# ---------------------------------------------------------------- greyscale check

def mix_hex(top: str, ground: str, alpha: float) -> str:
    """`top` laid over `ground` at opacity `alpha`, mixed on the gamma-coded values the way QGIS blends."""
    return rgb_to_hex(alpha * hex_to_rgb(top) + (1 - alpha) * hex_to_rgb(ground))


def colour_of(T: Tokens, value):
    """The hex of a layer colour given as an alias, or None for anything else (check_symbols reports a missing key)."""
    return T.resolve(value)[1] if isinstance(value, str) and value else None


def usable_layers(symbol: dict) -> list:
    """The layers of a symbol that are dicts of a known kind with every required key; [] if `layers` is no list."""
    layers = symbol.get("layers")
    if not isinstance(layers, list):
        return []
    return [layer for layer in layers
            if isinstance(layer, dict) and layer.get("kind", "line") in LAYER_KEYS and not missing_keys(layer)]


def layer_alpha(layer: dict) -> float:
    """The opacity of a layer, 0…1; 1 when absent or not a number."""
    opacity = layer.get("opacity", 1.0)
    return min(max(opacity, 0.0), 1.0) if is_number(opacity) else 1.0


def area_facts(T: Tokens, symbol: dict, ground: str) -> dict:
    """What the greyscale check needs of an area symbol.

    fills: [(fill hex, that fill mixed with the ground by its opacity)] · tone: the mix of the top fill, or None ·
    outlines: the luma of each outline colour · form: a hatch or pattern layer, also of a kind this build does not
    know yet (a `pattern` layer counts by its name)."""
    fills, outlines = [], []
    for layer in usable_layers(symbol):
        if layer.get("kind") != "fill":
            continue
        colour = colour_of(T, layer.get("color"))
        if colour is None:
            continue
        fills.append((colour, mix_hex(colour, ground, layer_alpha(layer))))
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            outlines.append(luma(outline))
    raw = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
    form = any(isinstance(layer, dict) and layer.get("kind") in FORM_FEATURES for layer in raw)
    return {"fills": fills, "tone": fills[-1][1] if fills else None, "outlines": outlines, "form": form}


def line_facts(T: Tokens, symbol: dict, ground: str):
    """What the greyscale check needs of a line symbol, or None without a drawable line layer.

    colour: the top line mixed with the ground · dash: its dash as numbers · extras: casing, ticks or marker
    present · width: the widest line after expanding casings (mm)."""
    layers = usable_layers(symbol)
    lines = [layer for layer in expand_casing(T, layers) if layer.get("kind", "line") == "line"]
    colour = colour_of(T, lines[-1].get("color")) if lines else None
    if colour is None:
        return None
    dash = lines[-1].get("dash")
    return {"colour": mix_hex(colour, ground, layer_alpha(lines[-1])),
            "dash": tuple(T.number(v) for v in dash) if isinstance(dash, list) else (),
            "extras": any(layer.get("kind") in ("casing", "ticks", "marker") for layer in layers),
            "width": max(T.number(layer["width"]) for layer in lines)}


def tells_apart(area: dict, tones: tuple) -> bool:
    """True if the area has a form feature: a hatch or pattern, or an outline that differs from every tone in luma."""
    return area["form"] or any(all(abs(outline - luma(tone)) >= LUMA_STEP_MIN - 1e-9 for tone in tones)
                               for outline in area["outlines"])


def look_alike_lines(first: dict, second: dict) -> bool:
    """True if two lines differ neither in tone, nor in dash, nor in build, nor in width by a factor of 1.5."""
    narrow, wide = sorted((first["width"], second["width"]))
    return (abs(luma(first["colour"]) - luma(second["colour"])) < LUMA_STEP_MIN - 1e-9
            and first["dash"] == second["dash"] and first["extras"] == second["extras"]
            and not (narrow > 0 and wide / narrow >= 1.5))


def declared_pairs(T: Tokens, areas: dict, known: set) -> set:
    """The pairs named in `touches`, as frozensets of two symbol ids. A malformed entry is an error in every format.

    `touches` lists symbol ids written "meadow", "symbol.meadow" or "{symbol.meadow}"; `areas` is {id: symbol
    object} of the area symbols, `known` every symbol id."""
    pairs = set()
    for where, symbol in areas.items():
        touches = symbol.get("touches")
        if touches is None:
            continue
        if not isinstance(touches, list):
            T.errors.append(f"{where}: touches must be a list of symbol ids")
            continue
        for ref in touches:
            if not isinstance(ref, str):
                T.errors.append(f"{where}: touches entries must be symbol ids (strings), not {ref!r}")
                continue
            other = ref.strip("{}")
            other = other if other.startswith("symbol.") else f"symbol.{other}"
            if other in areas:
                if other != where:
                    pairs.add(frozenset((where, other)))
            elif other in known:
                T.errors.append(f"{where}: touches {ref!r} is not an area symbol")
            else:
                T.errors.append(f"{where}: touches {ref!r} points at no symbol")
    return pairs


def check_greyscale(T: Tokens, symbols: list, settings: dict) -> list:
    """Does the style still read in greyscale print? Returns rows {symbol, colour, luma, finding}; [] when print.greyscale is off.

    The colour of an area is its fill mixed with the ground by the fill's opacity (no ground: white); luma is
    Rec. 709 on the gamma-coded values. (a) A fill other than the ground itself must have luma <= LUMA_TINT_MAX.
    (b) Two areas that `touches` names differ by LUMA_STEP_MIN in luma, or one has a form feature (hatch, pattern,
    an outline apart from both fills): a finding is a requirement from 1.0. Two areas of one legend group that
    close and not named get a warning. (c) Two lines of one group alike in tone, dash, build and width get a hint.
    `symbols` is the list of (path, group) from groups_with; `settings` is print_settings."""
    if not settings["greyscale"]:
        return []
    ground = settings["ground_hex"] or "#ffffff"
    rows = []

    def found(where: str, colour: str, tone: float, message: str, hard: bool) -> None:
        rows.append({"symbol": where, "colour": colour, "luma": tone, "finding": message.removeprefix(f"{where}: ")})
        if hard:
            require(T, False, message)
        else:
            T.warnings.append(message)

    areas = dict(symbol_objects(symbols, ("area",)))
    facts = {where: area_facts(T, symbol, ground) for where, symbol in areas.items()}
    for where, area in facts.items():
        for colour, mixed in area["fills"]:
            if colour != ground and luma(mixed) > LUMA_TINT_MAX + 1e-9:
                found(where, mixed, luma(mixed), f"{where}: luma {luma(mixed):.2f} > {LUMA_TINT_MAX} — "
                      "a tint with meaning vanishes in greyscale print", True)
    declared = declared_pairs(T, areas, {where for where, _symbol in symbol_objects(symbols)})
    for first, second in itertools.combinations(facts, 2):
        a, b = facts[first], facts[second]
        group = areas[first].get("group")
        is_declared = frozenset((first, second)) in declared
        same_group = isinstance(group, str) and group == areas[second].get("group")
        if a["tone"] is None or b["tone"] is None or not (is_declared or same_group):
            continue
        tones = (a["tone"], b["tone"])
        gap = abs(luma(tones[0]) - luma(tones[1]))
        if gap >= LUMA_STEP_MIN - 1e-9 or tells_apart(a, tones) or tells_apart(b, tones):
            continue
        numbers = f"luma {luma(tones[0]):.2f} and {luma(tones[1]):.2f}, {gap:.2f} apart < {LUMA_STEP_MIN}"
        if is_declared:
            found(first, tones[0], luma(tones[0]), f"{first} and {second} touch ({numbers}) and neither has a hatch, "
                  "a pattern or an outline that differs from both — they merge in greyscale print", True)
        else:
            found(first, tones[0], luma(tones[0]), f"{first} and {second} (group {group!r}) are close in grey ({numbers}) "
                  "with no hatch, pattern or contrasting outline — if they touch, name them in touches and add one", False)
    line_symbols = dict(symbol_objects(symbols, ("line",)))
    lines = {where: line_facts(T, symbol, ground) for where, symbol in line_symbols.items()}
    for first, second in itertools.combinations([where for where, fact in lines.items() if fact], 2):
        group = line_symbols[first].get("group")
        if isinstance(group, str) and group == line_symbols[second].get("group") and look_alike_lines(lines[first], lines[second]):
            found(first, lines[first]["colour"], luma(lines[first]["colour"]), f"{first} and {second} (group {group!r}) "
                  "look alike in greyscale (same tone, dash, build and width) — distinguish them by dash, casing or width", False)
    return rows


def greyscale_report(rows: list, checked: bool = True) -> list:
    """The ## Greyscale section: a table of findings, "none" without any, a note when print.greyscale is off."""
    lines = ["## Greyscale", ""]
    if not checked:
        return lines + ["not checked — print.greyscale is false", ""]
    if not rows:
        return lines + ["none", ""]
    lines += ["| symbol | colour | luma | finding |", "|---|---|---|---|"]
    lines += [f"| {r['symbol']} | {r['colour']} | {r['luma']:.2f} | {r['finding']} |" for r in rows]
    return lines + [""]


def restores(T: Tokens, target: str, source: str) -> bool:
    """True if `target` is (an alias chain to) a restored tone that restores exactly `source`."""
    for path in T.chain(target):
        if path.startswith(RESTORED + ".") and ext(T.flat[path]).get("from") == "{" + source + "}":
            return True
    return False


def source_elements(T: Tokens) -> list:
    """Paths of everything the source has: palette tones, symbols, type roles, sizes under "source"."""
    if SOURCE not in T.data:
        return []
    elements = []
    for path, _token in walk(T.data[SOURCE], (SOURCE,)):
        elements.append(".".join(path))
    for path, _group in groups_with(T.data[SOURCE], "symbol", (SOURCE,), include_source=True):
        elements.append(".".join(path))
    return elements


def check_tailoring(T: Tokens, tailoring: dict) -> list:
    """Every source element needs a decision; every decision must be well-formed. Returns rows for the report."""
    decisions = tailoring.get("decisions", [])
    covered = set()
    rows = []
    for number, d in enumerate(decisions, start=1):
        label = f"tailoring decision {number}"
        kind = d.get("decision")
        if kind not in DECISIONS:
            T.errors.append(f"{label}: decision {kind!r} is not one of {DECISIONS}")
        if d.get("by") not in DECIDED_BY:
            T.errors.append(f"{label}: 'by' must be one of {DECIDED_BY}")
        source = d.get("from")
        target = d.get("to")
        if kind in ("keep", "adapt", "drop") and not source:
            T.errors.append(f"{label}: {kind} needs 'from' (a path under source)")
        if kind == "add" and source:
            T.errors.append(f"{label}: add has no 'from' — use adapt if it grows out of a source element")
        if kind in ("keep", "adapt", "add") and not target:
            T.errors.append(f"{label}: {kind} needs 'to' (a path in the design system)")
        if source:
            if not T.has_path(source):
                T.errors.append(f"{label}: 'from' {source} does not exist")
            covered.add(source)
        if target and not T.has_path(target):
            T.errors.append(f"{label}: 'to' {target} does not exist")
        if kind == "keep" and source in T.flat and target in T.flat:
            if T.flat[source].get("$type") == "color":
                same = T.resolve(source)[1] == T.resolve(target)[1] or restores(T, target, source)
                if not same:
                    T.warnings.append(f"{label}: keep, but {target} differs from {source} — call it adapt")
        rows.append(d)
    for element in source_elements(T):
        if element not in covered:
            T.errors.append(f"{element}: no tailoring decision (keep, adapt or drop)")
    return rows


# ---------------------------------------------------------------- QGIS

def rgba(hex_colour: str, alpha: float = 1.0) -> str:
    """'#3c3955' → '60,57,85,255' (QGIS colour string)."""
    digits = normalise_hex(hex_colour)[1:]
    red = int(digits[0:2], 16)
    green = int(digits[2:4], 16)
    blue = int(digits[4:6], 16)
    return f"{red},{green},{blue},{int(round(alpha * 255))}"


def opt(name: str, value) -> str:
    return f'      <Option name="{name}" type="QString" value={quoteattr(str(value))}/>'


def expand_casing(T: Tokens, layers: list) -> list:
    """Turn every `casing` layer into a concrete line: width = the line above + 2 × the casing width.

    A casing is the edge of a street: it belongs to the line it lies under, so its width is stated
    per side (usually a hairline step) instead of as a total that has to be kept in sync by hand."""
    concrete = []
    for index, layer in enumerate(layers):
        if not isinstance(layer, dict):
            continue   # check_symbols reports it
        if layer.get("kind") != "casing":
            concrete.append(layer)
            continue
        above = layers[index + 1] if index + 1 < len(layers) else None
        if not isinstance(above, dict) or above.get("kind", "line") != "line":
            T.errors.append("a casing layer must lie directly under a line layer")
            continue
        if "width" not in above or "width" not in layer:
            continue   # check_symbols reports the missing width
        line = dict(layer)
        line["kind"] = "line"
        line["width"] = round(T.number(above["width"]) + 2 * T.number(layer["width"]), 3)
        for key in ("cap", "join", "dash"):
            if key in above and key not in line:
                line[key] = above[key]
        concrete.append(line)
    return concrete


def qgis_layer(T: Tokens, layer: dict):
    """One symbol layer → (QGIS layer class, list of <Option> lines), or None.

    None for a layer QGIS cannot take: an unknown kind, a colour that is no alias, a ticks layer without a tick colour,
    a pattern without a ground (check_symbols has reported what is wrong). A pattern comes out as its ground only."""
    kind = layer.get("kind", "line")
    colour = colour_of(T, layer.get("color"))
    n = T.number   # widths and sizes may be numbers or aliases to size steps
    alpha = layer_alpha(layer)
    if kind == "pattern":
        ground = colour_of(T, layer.get("ground"))
        if ground is None:
            return None
        return "SimpleFill", [opt("color", rgba(ground)), opt("style", "solid"), opt("outline_style", "no")]
    if kind == "ticks":
        if not isinstance(layer.get("tick"), dict) or colour_of(T, layer["tick"].get("color")) is None:
            return None
    elif colour is None:
        return None
    if kind == "line":
        options = [opt("line_color", rgba(colour, alpha)), opt("line_width", n(layer["width"])),
                   opt("line_width_unit", "MM"), opt("capstyle", layer.get("cap", "flat")),
                   opt("joinstyle", layer.get("join", "miter"))]
        if isinstance(layer.get("dash"), list) and layer["dash"]:
            dash = ";".join(str(n(v)) for v in layer["dash"])
            options += [opt("use_custom_dash", 1), opt("customdash", dash), opt("customdash_unit", "MM")]
        if layer.get("offset"):
            options += [opt("offset", n(layer["offset"])), opt("offset_unit", "MM")]
        return "SimpleLine", options
    if kind == "fill":
        options = [opt("color", rgba(colour, alpha)), opt("style", "solid")]
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            options += [opt("outline_color", rgba(outline)), opt("outline_width", n(layer.get("outlineWidth", 0.15))),
                        opt("outline_width_unit", "MM"), opt("outline_style", "solid"), opt("joinstyle", "miter")]
        else:
            options += [opt("outline_style", "no")]
        return "SimpleFill", options
    if kind == "hatch":
        options = [opt("color", rgba(colour, alpha)), opt("lineangle", layer.get("angle", 45)),
                   opt("distance", n(layer.get("spacing", 1.5))), opt("distance_unit", "MM"),
                   opt("line_width", n(layer.get("width", 0.15))), opt("line_width_unit", "MM")]
        return "LinePatternFill", options
    if kind == "marker":
        options = [opt("name", layer.get("shape", "circle")), opt("color", rgba(colour, alpha)),
                   opt("size", n(layer["size"])), opt("size_unit", "MM")]
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            options += [opt("outline_color", rgba(outline)), opt("outline_width", n(layer.get("outlineWidth", 0.2))),
                        opt("outline_width_unit", "MM"), opt("outline_style", "solid")]
        else:
            options += [opt("outline_style", "no")]
        return "SimpleMarker", options
    if kind == "ticks":   # cross ties along the line (railway sleepers)
        options = [opt("interval", n(layer["interval"])), opt("interval_unit", "MM"),
                   opt("placements", "Interval"), opt("rotate", 1)]
        return "MarkerLine", options
    return None


def font_marker(T: Tokens, layer: dict) -> tuple:
    """The content of a marker (a digit, "i", "P") as a QGIS FontMarker layer on top of it."""
    size = T.number(layer["labelSize"]) if layer.get("labelSize") else round(0.7 * T.number(layer["size"]), 3)
    colour = colour_of(T, layer.get("labelColor")) or "#ffffff"
    return "FontMarker", [opt("chr", layer["label"]), opt("font", layer.get("labelFont", "Sans Serif")),
                          opt("font_style", "Bold"), opt("size", size), opt("size_unit", "MM"),
                          opt("color", rgba(colour)), opt("outline_width", 0)]


def qgis_layers(T: Tokens, layers: list):
    """(token layer, QGIS layer) pairs, bottom to top; a marker with a label gets a FontMarker above it.

    A layer of an unknown kind or without its required keys is skipped: check_symbols has reported it."""
    for layer in layers:
        if not isinstance(layer, dict) or missing_keys(layer):
            continue
        qgis = qgis_layer(T, layer)
        if qgis is None:
            continue
        yield layer, qgis
        if layer.get("kind") == "marker" and layer.get("label"):
            yield layer, font_marker(T, layer)


def qgis_xml(T: Tokens, symbols: list, prefix: str) -> str:
    """QGIS style library XML for all line, area and point symbols.

    A `pattern` layer is left out with a warning (only its `ground` is written, as a plain fill): kartengestaltung builds it."""
    qgis_type = {"line": "line", "area": "fill", "point": "marker"}
    out = ['<!DOCTYPE qgis_style>', '<qgis_style version="2">', ' <symbols>']
    for path, group in symbols:
        symbol = ext(group)["symbol"]
        if not isinstance(symbol, dict) or symbol.get("form") not in qgis_type:
            continue
        layers = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
        for layer in layers:
            if isinstance(layer, dict) and layer.get("kind") == "pattern" and not missing_keys(layer):
                T.warnings.append(f"{'.'.join(path)}: pattern layer not in qgis-symbols.xml — kartengestaltung builds it (0.10)")
        drawn = list(qgis_layers(T, expand_casing(T, layers)))
        if not drawn:
            continue   # nothing QGIS can take (a pattern without ground, only malformed layers): no empty symbol
        name = group.get("$description") or path[-1]
        legend_group = symbol.get("group")   # a malformed group is reported by check_symbols; leave it out of the tags
        tags = ",".join(x for x in (prefix, legend_group if isinstance(legend_group, str) else "") if x)
        out.append(f'  <symbol name={quoteattr(prefix + " · " + name)} type="{qgis_type[symbol["form"]]}" alpha="1" '
                   f'clip_to_extent="1" force_rhr="0" tags={quoteattr(tags)}>')
        for index, (layer, (layer_class, options)) in enumerate(drawn):
            out.append(f'   <layer class="{layer_class}" enabled="1" locked="0" pass="{index}">')
            out.append('    <Option type="Map">')
            out += options
            out.append('    </Option>')
            if layer_class == "MarkerLine":
                tick = layer["tick"]
                tick_colour = T.resolve(tick["color"])[1]
                out += [f'    <symbol name="@0@{index}" type="marker" alpha="1" clip_to_extent="1" force_rhr="0">',
                        '     <layer class="SimpleMarker" enabled="1" locked="0" pass="0">', '      <Option type="Map">',
                        opt("name", "line"), opt("angle", 90), opt("size", T.number(tick["length"])), opt("size_unit", "MM"),
                        opt("outline_color", rgba(tick_colour)), opt("outline_width", T.number(tick["width"])),
                        opt("outline_width_unit", "MM"), '      </Option>', '     </layer>', '    </symbol>']
            out.append('   </layer>')
        out.append('  </symbol>')
    out += [' </symbols>', '</qgis_style>', '']
    return "\n".join(out)


# ---------------------------------------------------------------- outputs

def write(directory: str, name: str, text: str) -> None:
    with open(os.path.join(directory, name), "w", encoding="utf-8") as f:
        f.write(text)


def css_font_stack(families) -> str:
    """['Fira Sans', 'sans-serif'] → '"Fira Sans", sans-serif'."""
    if not isinstance(families, list):
        families = [families]
    parts = []
    for family in families:
        parts.append(f'"{family}"' if " " in family else family)
    return ", ".join(parts)


def tokens_css(T: Tokens, palette: dict, hexes: dict, roles: dict, role_hex: dict, head: str) -> str:
    lines = [f"/* {head} */", ":root {"]
    for path, token in palette.items():
        value = token["$value"]
        line = f"  --{css_name(path)}: {hexes[path]};"
        if isinstance(value, dict) and value.get("components"):
            c = value["components"]
            line += f"  /* oklch({c[0]} {c[1]} {c[2]}) · {ext(token).get('status')} */"
        lines.append(line)
    for path, token in roles.items():
        match = ALIAS.match(token["$value"]) if isinstance(token["$value"], str) else None
        if match and (match.group(1) in palette or match.group(1) in roles):   # only a variable that is written out
            lines.append(f"  --{css_name(path)}: var(--{css_name(match.group(1))});")
        else:
            lines.append(f"  --{css_name(path)}: {role_hex[path]};")
    for path, token in T.design("number").items():
        value = token["$value"]
        match = ALIAS.match(value) if isinstance(value, str) else None
        if match:
            lines.append(f"  --{css_name(path)}: var(--{css_name(match.group(1))});")
        else:
            lines.append(f"  --{css_name(path)}: {value}{ext(token).get('unit', '')};")
    for path, token in T.design("typography").items():
        lines.append(f"  --font-{css_name(path.removeprefix('typography.'))}: {css_font_stack(token['$value']['fontFamily'])};")
    lines.append("}")
    return "\n".join(lines) + "\n"


def palette_gpl(palette: dict, hexes: dict, name: str) -> str:
    lines = ["GIMP Palette", f"Name: {name}", "Columns: 4", "#"]
    for path, token in palette.items():
        h = hexes[path]
        red, green, blue = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
        lines.append(f"{red:3d} {green:3d} {blue:3d}\t{path.removeprefix('palette.')} ({ext(token).get('status')})")
    return "\n".join(lines) + "\n"


def tokens_typ(T: Tokens, hexes: dict, roles: dict, role_hex: dict, head: str) -> str:
    lines = [f"// {head}", "#let palette = ("]
    for path, h in hexes.items():
        lines.append(f'  "{path.removeprefix("palette.")}": rgb("{h}"),')
    lines += [")", "#let role = ("]
    for path, token in roles.items():
        tones = [x for x in T.chain(token["$value"]) if x.startswith("palette.")]
        if tones:   # a palette tone in the chain: point at it
            lines.append(f'  "{path.removeprefix("role.")}": palette.at("{tones[0].removeprefix("palette.")}"),')
        else:       # the chain ends in the source (or a plain colour): write the resolved colour
            lines.append(f'  "{path.removeprefix("role.")}": rgb("{role_hex[path]}"),')
    lines.append(")")
    return "\n".join(lines) + "\n"


def restored_report(T: Tokens, rows: list) -> list:
    """The report section for restored.palette.*; empty when there is no such group."""
    if not rows:
        return []
    tones = {}                                   # source path → its restored token
    for token in T.of_type(RESTORED + ".palette.", "color").values():
        match = ALIAS.match(ext(token).get("from") or "")
        if match:
            tones[match.group(1)] = token
    lines = ["## Restored palette", "",
             "Presumed original state, kept apart from the measured tones; no output is generated from it. "
             "ΔE_OK is the shift from measured to restored.", "",
             "| source | measured | restored | ΔE_OK |", "|---|---|---|---|"]
    for source, measured, restored in rows:
        shift = delta_e_ok(oklch_to_oklab(hex_to_oklch(measured)), oklch_to_oklab(hex_to_oklch(restored)))
        clipped = " (clipped)" if ext(tones.get(source, {})).get("clipped") else ""
        lines.append(f"| {source} | {measured} | {restored}{clipped} | {shift:.3f} |")
    first = next(iter(tones.values()), {})       # the evidence is shared by all tones of one run
    evidence = ext(first).get("evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    residual = evidence.get("residual_dE_ok") if isinstance(evidence.get("residual_dE_ok"), dict) else {}
    limits = evidence.get("limits") if isinstance(evidence.get("limits"), dict) else {}

    def limit(key: str, old: float):
        """The limit restore_colors.py recorded in the evidence; a file from 0.8 has none, so the old number."""
        value = limits.get(key)
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else old
    lines.append("")
    if any(ext(t).get("status") == "assumed" for t in tones.values()):
        lines += ["Status: assumed — the white point only, no ink was fitted.", ""]
    if residual.get("median") is None:
        lines.append("Fit: no ink references; paper white point only.")
    else:
        lines.append(f"Fit residual ΔE_OK: median {residual['median']}, max {residual['max']} ({evidence.get('method')}).")
    if "recommend_restored" in evidence:
        verdict = "yes" if evidence["recommend_restored"] else "no"
        reason = evidence.get("recommend_reason")
        because = f" — {reason}" if verdict == "no" and reason else ""
        lines.append(f"Recommend restored for the design system: {verdict} (median ≤ {limit('median', 0.03)}, "
                     f"max ≤ {limit('max', 0.06)}, every fitted ink in at least two strong references){because}.")
    outliers = evidence.get("outliers")
    if isinstance(outliers, list):
        named = ", ".join(f"{o.get('name')} ({o.get('residual_dE_ok')})" for o in outliers if isinstance(o, dict))
        lines.append(f"Outlier references (ΔE_OK > {limit('outlier', 0.05)}, largest first): {named or 'none'}.")
    return lines + [""]


def product_line(product) -> str:
    """One product of the brief as a line: `name — medium, tool, format, scale, extent` (what is given)."""
    if not isinstance(product, dict):
        return str(product)
    details = [str(product[key]) for key in ("medium", "tool", "format", "scale", "extent")
               if non_empty(product.get(key)) or is_number(product.get(key))]
    return f"{product.get('name', '(no name)')} — {', '.join(details)}" if details else str(product.get("name", "(no name)"))


def tailoring_report(meta: dict, rows: list) -> list:
    tailoring = meta.get("tailoring")
    if not tailoring:
        return ["## Tailoring", "", "no source group and no decisions — the style was not tailored from a source", ""]
    lines = ["## Tailoring", ""]
    brief = tailoring.get("brief", {}) if isinstance(tailoring, dict) else {}
    for key, value in (brief.items() if isinstance(brief, dict) else ()):   # a brief that is no object: check_brief says so
        if key == "products" and isinstance(value, list):
            lines.append("- **products:**")
            lines += [f"  - {product_line(product)}" for product in value]
        else:
            lines.append(f"- **{key}:** {value}")
    lines += ["", "| from | decision | to | by | reason |", "|---|---|---|---|---|"]
    for d in rows:
        lines.append(f"| {d.get('from', '—')} | {d.get('decision')} | {d.get('to', '—')} | {d.get('by')} | {d.get('reason', '')} |")
    open_questions = [d for d in rows if d.get("by") == "assumption"]
    lines += ["", "### Decided by assumption — confirm with the user", ""]
    if open_questions:
        for d in open_questions:
            lines.append(f"- {d.get('from') or d.get('to')}: {d.get('decision')} — {d.get('reason', '')}")
    else:
        lines.append("none")
    lines.append("")
    return lines


def contract_report(meta: dict, print_: dict) -> list:
    """The ## Contract section: what kartengestaltung reads (products, content classes, print, screen zoom rule)."""
    tailoring = meta.get("tailoring")
    brief = tailoring.get("brief") if isinstance(tailoring, dict) else None
    products = brief.get("products") if isinstance(brief, dict) else None
    names = [p.get("name") for p in products if isinstance(p, dict) and non_empty(p.get("name"))] if isinstance(products, list) else []
    content = meta.get("content")
    screen = meta.get("screen")
    lines = ["## Contract", "",
             "Products: " + (", ".join(names) if names else "none"),
             f"Content classes: {len(content) if isinstance(content, dict) else 0}",
             f"Print: paper {print_['paper']}, ground {print_['ground_hex'] or 'none'}, "
             f"greyscale {'on' if print_['greyscale'] else 'off'}"]
    if isinstance(screen, dict) and screen.get("zoom") is not None:
        lines.append("Screen zoom rule: present (MapLibre sizes are built by kartengestaltung)")
    else:
        lines.append("Screen zoom rule: none")
    return lines + [""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tokens")
    parser.add_argument("--out", required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    with open(args.tokens, encoding="utf-8") as f:
        data = json.load(f)
    T = Tokens(data)
    T.base_dir = os.path.dirname(os.path.abspath(args.tokens))
    version = format_version(T)
    T.strict = version != LEGACY
    meta = ext(data)
    prefix = meta.get("qgisPrefix") or meta.get("prefix", "ds")
    name = meta.get("name", prefix)
    os.makedirs(args.out, exist_ok=True)
    head = f"generated from {os.path.basename(args.tokens)} — do not edit"

    palette = T.of_type("palette.", "color")
    roles = T.of_type("role.", "color")
    symbols = list(groups_with(data, "symbol"))

    hexes = check_palette(T, palette, "")
    check_palette(T, T.of_type(SOURCE + ".", "color"), "")
    restored_rows = check_restored(T)
    check_map(T)
    check_symbols(T, symbols)
    check_extension_rules(T, symbols)
    check_brief(T)
    check_content(T, symbols)
    print_ = print_settings(T)
    check_screen(T)
    grey_rows = check_greyscale(T, symbols, print_)
    role_hex = {}
    for path, token in roles.items():
        role_hex[path] = T.resolve(token["$value"])[1]
    for path, token in T.design("typography").items():
        size = token["$value"].get("fontSize", {})
        if isinstance(size, dict) and size.get("unit") == "px" and float(size.get("value", 0)) % 1:
            T.warnings.append(f"{path}: fontSize {size['value']}px looks converted from pt — set the screen size "
                              "as whole px; the print size belongs in printSize (pt)")
    for path, token in T.design("number").items():
        if isinstance(token["$value"], (int, float)) and ext(token).get("status") not in STATUS:
            T.errors.append(f"{path}: status missing or unknown ({ext(token).get('status')}); one of {STATUS}")
    tailoring_rows = check_tailoring(T, meta.get("tailoring", {}))

    write(args.out, "tokens.css", tokens_css(T, palette, hexes, roles, role_hex, head))
    write(args.out, "palette.gpl", palette_gpl(palette, hexes, name))
    write(args.out, "qgis-symbols.xml", qgis_xml(T, symbols, prefix))
    maplibre = {}
    for path, h in list(hexes.items()) + list(role_hex.items()):
        maplibre["{" + path + "}"] = h
    write(args.out, "maplibre-colors.json", json.dumps(maplibre, indent=2, ensure_ascii=False) + "\n")
    write(args.out, "tokens.typ", tokens_typ(T, hexes, roles, role_hex, head))

    # report.md
    report = [f"# Report — {name}", "", f"_{head}_", ""]
    report += [f"**Format:** {version}" if T.strict else
               f"**Format:** {version} — see tokens-format.md, *Changes from 0.x*", ""]
    tally = {}
    for token in palette.values():
        status = ext(token).get("status")
        tally[status] = tally.get(status, 0) + 1
    report.append("**Palette provenance:** " + ", ".join(f"{k} {v}" for k, v in tally.items()))
    report += ["", "## Contrast (WCAG 2.x)", "", "| role | on | ratio | required | |", "|---|---|---|---|---|"]
    grounds = set()
    for path, token in roles.items():
        for ground in ext(token).get("on", []):
            ground_path, ground_hex = T.resolve(ground)
            grounds.add(ground_path)
            ratio = contrast(role_hex[path], ground_hex)
            required = 3.0 if ext(token).get("contrast") == "large" else 4.5
            mark = "✓" if ratio >= required else "✗"
            report.append(f"| {path} | {ground.strip('{}')} | {ratio:.2f} | {required} | {mark} |")
            if ratio < required:
                T.errors.append(f"{path} on {ground}: contrast {ratio:.2f} < {required}")
    used = set(grounds)
    for token in roles.values():
        used.update(T.chain(token["$value"]))
    unused = [p for p in palette if p not in used]
    if unused:
        T.warnings.append("palette tones without a role: " + ", ".join(unused))
    report += ["", "## Palette without a role", "", ", ".join(unused) or "none", ""]
    report += restored_report(T, restored_rows)
    report += tailoring_report(meta, tailoring_rows)
    report += contract_report(meta, print_)
    report += greyscale_report(grey_rows, print_["greyscale"])
    report += ["## Assumptions", ""]
    report += [f"- {x}" for x in meta.get("assumptions", [])] or ["none recorded"]
    T.errors = list(dict.fromkeys(T.errors))   # drop duplicates, keep order (like Array#uniq)
    problems = [f"- ✗ {e}" for e in T.errors] + [f"- ! {w}" for w in T.warnings]
    report += ["", "## Problems", ""] + (problems or ["none"])
    write(args.out, "report.md", "\n".join(report) + "\n")

    print(f"→ {args.out}: tokens.css, palette.gpl, qgis-symbols.xml ({len(symbol_objects(symbols, DRAWN_FORMS))} symbols), maplibre-colors.json, "
          f"tokens.typ, report.md — {len(T.errors)} errors, {len(T.warnings)} warnings")
    for e in T.errors:
        print("  ✗", e)
    for w in T.warnings:
        print("  !", w)
    if version == LEGACY and any(w.endswith("(required from format 1.0)") for w in T.warnings):
        print("  format 0.x: see tokens-format.md, Changes from 0.x")
    if args.check and T.errors:
        sys.exit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
