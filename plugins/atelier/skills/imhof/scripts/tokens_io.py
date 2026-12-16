# shared with imhof/kanevas — maintained in kanevas; tests/test_shared_copies.py keeps the copies equal
"""Reading a tokens.json: the token tree, alias resolution, the format version, the layer keys of a symbol,
the media of the text halo and the type roles with a print knockout.

Needs: Python 3, numpy (through colorspace.py next to it).

    import tokens_io
    T = tokens_io.load("tokens.json")         # a Tokens: T.flat, T.resolve("{role.map.water}"), T.errors, T.warnings
    tokens_io.variable_name("role.map.water") # "tok_role_map_water", the QGIS project variable of a token
    tokens_io.halo_media(T)                   # ("print", "screen"), ("screen",) … or () without role.text.halo
    tokens_io.knockout_roles(T)               # ["typography.water", …]: the roles with knockout: true

The tokens.json format is in imhof's references/tokens-format.md. This module only reads: the checks that
report on a file (build_tokens.py in imhof) and the files that are written from it (map_assets.py) live elsewhere.
It is shared by imhof and kanevas; kanevas is where it is maintained.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an
f-string f"{x}" is "#{x}", `yield` in a function makes it a lazy Enumerator, and `def f(x: str) -> int:`
only annotates types (nothing is enforced).
"""
import json
import os
import re

from colorspace import normalise_hex, oklch_to_hex

EXT = "de.sternprodukt"
ALIAS = re.compile(r"^\{([^{}]+)\}$")
SOURCE = "source"
RESTORED = "restored"
FORMAT_VERSIONS = ("1.0",)
MEDIA = ("print", "screen")        # the media a style is made for; a text halo may name some of them (halo_media)
HALO_ROLE = "role.text.halo"
LEGACY = "0.x"     # a file without formatVersion
EXTENSIONS_PATH = "$extensions."   # a tailoring path that starts here points into the root extension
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
    # `density` {"1:n": spacing in mm} for other scales. The drawing is the specimens'; QGIS and MapLibre follow in kanevas.
    "pattern": {"required": ("tile", "color", "size", "spacing"), "optional": ("ground", "angle", "density")},
}
TICK_KEYS = ("length", "width", "color")


# ---------------------------------------------------------------- reading the token tree

def ext(node: dict) -> dict:
    """The de.sternprodukt extension of a node, or an empty dict."""
    extensions = node.get("$extensions") or {}
    return extensions.get(EXT, {})


def is_number(value) -> bool:
    """True for an int or float; a bool is not a number here (JSON true is not a width)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def halo_media(T: "Tokens") -> tuple:
    """The media that draw the text halo: () without a role.text.halo, else its `media` in the order of MEDIA.

    `media` is optional in the role's extension and defaults to both media, which is what 0.10 drew. A `media` that
    is not a list of print and screen is the check's to report (build_tokens.py); it reads as the default here."""
    if HALO_ROLE not in T.flat:
        return ()
    media = ext(T.flat[HALO_ROLE]).get("media", MEDIA)
    if not isinstance(media, list) or any(m not in MEDIA for m in media):
        return MEDIA
    return tuple(m for m in MEDIA if m in media)


def knockout_roles(T: "Tokens") -> list:
    """The paths of the type roles that ask for a print knockout (`knockout: true` in their extension), sorted."""
    return sorted(path for path, token in T.design("typography").items() if ext(token).get("knockout") is True)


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


def colour_of(T: Tokens, value):
    """The hex of a layer colour given as an alias, or None for anything else (check_symbols reports a missing key)."""
    return T.resolve(value)[1] if isinstance(value, str) and value else None


def layer_alpha(layer: dict) -> float:
    """The opacity of a layer, 0…1; 1 when absent or not a number."""
    opacity = layer.get("opacity", 1.0)
    return min(max(opacity, 0.0), 1.0) if is_number(opacity) else 1.0


def special_file(symbol: dict, symbol_id: str, base_dir: str):
    """The SVG a `special` symbol is drawn from, as written in the file, or None.

    Its `svg`; without one (a 0.x file) `symbols/<id>.svg` beside tokens.json, if that exists."""
    svg = symbol.get("svg")
    if svg is not None:
        return svg if isinstance(svg, str) and svg.strip() else None
    fallback = f"symbols/{symbol_id}.svg"
    return fallback if os.path.isfile(os.path.join(base_dir, fallback)) else None


def load(path: str) -> Tokens:
    """Read a tokens.json (UTF-8) into a Tokens, with base_dir set to its folder and strict set from its format version.

    A formatVersion that is not known adds an error to T.errors and leaves strict False, like a 0.x file."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    T = Tokens(data)
    T.base_dir = os.path.dirname(os.path.abspath(path))
    T.strict = format_version(T) != LEGACY
    return T


def variable_name(path: str) -> str:
    """The QGIS project variable of a token: 'role.map.water' → 'tok_role_map_water' ('.' and '-' become '_')."""
    return "tok_" + path.replace(".", "_").replace("-", "_")
