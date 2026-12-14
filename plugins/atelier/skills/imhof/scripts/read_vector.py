#!/usr/bin/env python3
"""Read fill colours, strokes and type from a vector PDF or an SVG map, so imhof can adopt the values with evidence.

Needs: Python 3, numpy (via colorspace.py). SVG: nothing else (standard library XML). PDF: pdfplumber
(`make deps-vector`); without it a PDF exits 2 with "PDF needs pdfplumber (make deps-vector)".

    python3 read_vector.py FILE --out DIR [--sheet-mm WxH] [--page N]

Writes DIR/vector.json and DIR/vector.md (the same as tables). vector.json:

    {"file", "kind": "svg|pdf", "units": "mm|user", "mm_per_unit", "width_mm", "height_mm", "width_user",
     "height_user", "notes": [...],
     "fills":   [{"hex", "cmyk", "opacity", "count", "examples"}],
     "strokes": [{"hex", "cmyk", "width_mm", "width_user", "opacity", "count", "examples"}],
     "type":    [{"family", "size_pt", "size_user", "hex", "cmyk", "opacity", "count", "examples"}],
     "spot_colours": [{"name", "alternate_cmyk"}]}        (PDF only)

Everything is sorted by count, descending. Identical values are merged: hex and width_mm are rounded to 0.01 mm,
sizes to 0.1 pt. `examples` lists at most 5 references: the SVG `id` or `<tag>#n` (n counts the elements of that
tag in document order), for PDF `p<page>:<rect|curve|line|char>#n`. A PDF type entry counts characters, an SVG
type entry counts text elements. `opacity` is the alpha the colour is drawn with (0…1; the same hex at another
opacity is its own entry); null in a PDF, where it is not read per object.

SVG: colours come from attributes, from `style="..."` and from simple class rules `.cls{...}` in `<style>`;
they inherit over `<g>`. A stroke width or font size is multiplied by the uniform scale of the transforms of the
element and its ancestors (sqrt(|det|)); a non-uniform scale gives a note. The physical size comes from
`width`/`height` in mm, cm, in or pt against the `viewBox`, otherwise from --sheet-mm, otherwise the file has
`units: "user"`, widths stay in `width_user` and a note asks for --sheet-mm (no millimetres are invented). Without a viewBox a width in mm is
a defined size (one user unit = one CSS pixel). Lengths with units (stroke-width:0.35mm) are CSS lengths: 1 mm =
96/25.4 user units, as for font sizes. References count every element of a tag in the whole document, also
those inside <defs>.
`<use href="#id">` (also xlink:href) is followed: the referenced element, for a `<symbol>` its children, is drawn
with the use's style inherited and its transform composed with translate(x, y) (x and y with units, as 10mm, converted like stroke-width; and a symbol's viewBox fitted into
the use's width and height); what it draws is referenced as the use's `id` or `use#n`. An href that points nowhere
gives a note, a use that refers to itself is stopped with a note.
Opacity: `opacity` multiplies down the groups (and from a `<symbol>`'s own `opacity` into every use of it), `fill-opacity` and `stroke-opacity` inherit; the product is the
entry's `opacity`, and a note says that such a colour looks lighter on paper than its hex.
Gradients and patterns (`url(...)` paints) are skipped with a note.

PDF (pdfplumber, page --page, default 1): fills, strokes and characters give the colour as a number (grey), a
3-tuple (RGB) or a 4-tuple (CMYK, kept in `cmyk`; the hex is naive, no ICC profile). Line widths come in pt
(already scaled by pdfplumber with the current transformation) and are converted to mm.
Spot colours: pdfplumber gives only the tint (0.5), not the name of the separation. The script reads the
Separation and DeviceN colour spaces from the page resources and lists them under "spot_colours" with the
alternate at full tint (only when the tint transform is a plain exponential function with C1 and the alternate
is DeviceCMYK, else null with a note; the hex of a partial tint follows C0 and N). A one-component colour on
a page with exactly one separation gets "spot": "<name>" and "tint": 0.5; with several separations "spot" is null and a note says so; on a page without
separations it is a grey. pdfminer knows the colour space of a path only while it paints it, so the script
copies it onto the objects during that one page (a patch of pdfminer's paint_path, undone afterwards); a
DeviceGray line beside a separation stays grey. Without that, a note says one-component colours are read as tints.
A /All or /None separation is listed but never taken for "the one separation". A broken or encrypted PDF exits 2.
Transparency (ExtGState ca/CA below 1) is only noted, with its values.

For a Ruby reader: `dict.setdefault(key, {...})` is `hash[key] ||= {...}`; `sorted(..., key=...)` is `sort_by`;
`f"{x:.2f}"` is `format("%.2f", x)`; a tuple used as a dict key is an array used as a hash key.
"""
import argparse
import contextlib
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import normalise_hex  # noqa: E402

PT_PER_MM = 72 / 25.4
PX_MM = 25.4 / 96                    # one CSS pixel, the SVG user unit when the file has no viewBox
MAX_EXAMPLES = 5
PHYSICAL_UNITS_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72}
CSS_PX_PER_UNIT = {"px": 1.0, "pt": 96 / 72, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0, "pc": 16.0}
NAMED_COLOURS = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "lime": "#00ff00", "blue": "#0000ff",
                 "yellow": "#ffff00", "cyan": "#00ffff", "aqua": "#00ffff", "magenta": "#ff00ff",
                 "fuchsia": "#ff00ff", "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0",
                 "maroon": "#800000", "olive": "#808000", "green": "#008000", "purple": "#800080",
                 "teal": "#008080", "navy": "#000080", "orange": "#ffa500"}
SKIPPED_CONTAINERS = {"defs", "clipPath", "mask", "pattern", "marker", "symbol", "linearGradient",
                      "radialGradient", "style", "title", "desc", "metadata"}
SHAPES = {"rect", "circle", "ellipse", "path", "polygon", "polyline", "line"}
TEXTS = {"text", "tspan", "textPath"}
INHERITED = ("fill", "stroke", "stroke-width", "font-family", "font-size", "fill-opacity", "stroke-opacity")
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"


def fail(message: str):
    """One line on stderr, exit 2 (as for a missing pdfplumber)."""
    print(f"read_vector.py: {message}", file=sys.stderr)
    sys.exit(2)


class Collector:
    """Merges identical values: `add(table, key, entry, example)` counts and keeps at most 5 examples."""

    def __init__(self):
        self.tables = {"fills": {}, "strokes": {}, "type": {}}
        self.notes: list[str] = []

    def add(self, table: str, key: tuple, entry: dict, example: str):
        found = self.tables[table].setdefault(key, dict(entry, count=0, examples=[]))
        found["count"] += 1
        if len(found["examples"]) < MAX_EXAMPLES and example not in found["examples"]:
            found["examples"].append(example)

    def note(self, text: str):
        if text not in self.notes:
            self.notes.append(text)

    def sorted(self, table: str) -> list[dict]:
        return sorted(self.tables[table].values(), key=lambda e: -e["count"])    # stable: ties keep file order


def naive_cmyk_hex(cmyk) -> str:
    c, m, y, k = (min(max(float(v), 0.0), 1.0) for v in cmyk)
    return "#%02x%02x%02x" % tuple(round(255 * (1 - v) * (1 - k)) for v in (c, m, y))


def grey_hex(value: float) -> str:
    g = round(255 * min(max(float(value), 0.0), 1.0))
    return "#%02x%02x%02x" % (g, g, g)


# ---------------------------------------------------------------- SVG

def local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def parse_declarations(text: str) -> dict:
    out = {}
    for part in text.split(";"):
        if ":" in part:
            name, value = part.split(":", 1)
            out[name.strip().lower()] = value.strip()
    return out


def parse_class_rules(root, collector) -> dict:
    """{class name: declarations} from every <style>; selectors other than a single `.class` are counted in a note."""
    rules, skipped = {}, 0
    for el in root.iter():
        if local(el.tag) != "style" or not el.text:
            continue
        css = re.sub(r"/\*.*?\*/", "", el.text, flags=re.S)
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            declarations = parse_declarations(body)
            for selector in selectors.split(","):
                match = re.fullmatch(r"\s*\.([\w-]+)\s*", selector)
                if match:
                    rules.setdefault(match.group(1), {}).update(declarations)
                else:
                    skipped += 1
    if skipped:
        collector.note(f"{skipped} <style> selector(s) other than a plain .class were not read")
    return rules


def parse_transform(text: str) -> tuple:
    """A transform list as one matrix (a, b, c, d, e, f)."""
    result = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(x) for x in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", args)]
        if name == "matrix" and len(v) == 6:
            m = tuple(v)
        elif name == "translate" and v:
            m = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and v:
            m = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate" and v:
            t = math.radians(v[0])
            cos, sin = math.cos(t), math.sin(t)
            m = (cos, sin, -sin, cos, 0, 0)
            if len(v) == 3:
                m = multiply((1, 0, 0, 1, v[1], v[2]), multiply(m, (1, 0, 0, 1, -v[1], -v[2])))
        elif name == "skewX" and v:
            m = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY" and v:
            m = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        else:
            continue
        result = multiply(result, m)
    return result


def multiply(p: tuple, q: tuple) -> tuple:
    a1, b1, c1, d1, e1, f1 = p
    a2, b2, c2, d2, e2, f2 = q
    return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)


def uniform_scale(matrix: tuple) -> tuple[float, bool]:
    """sqrt(|det|), and whether the scale differs between the axes."""
    a, b, c, d = matrix[:4]
    sx, sy = math.hypot(a, b), math.hypot(c, d)
    return math.sqrt(abs(a * d - b * c)), max(sx, sy) > 0 and abs(sx - sy) > 0.01 * max(sx, sy)


def parse_length(text):
    """(number, unit) from '200mm', '12', '3.5pt'; None when it is not a plain length (%, em, empty)."""
    match = re.fullmatch(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*([a-zA-Z]*)\s*", text or "")
    if not match:
        return None
    return float(match.group(1)), match.group(2).lower()


def use_offset(el) -> tuple:
    """The `x`, `y` of a <use> as user units. Lengths with units follow the CSS conversion of stroke-width
    (1 mm = 96/25.4 units); anything that is not a plain length counts as 0."""
    def user_units(name):
        length = parse_length(el.get(name))
        return length[0] * CSS_PX_PER_UNIT.get(length[1], 1.0) if length else 0.0
    return user_units("x"), user_units("y")


def parse_paint(value: str, collector):
    """'#rrggbb' for a colour, None for none/transparent or a paint that is not a plain colour."""
    value = (value or "").strip().lower()
    if value in ("", "none", "transparent"):
        return None
    if value.startswith("url("):
        collector.note("fills or strokes with url(...) paints (gradients, patterns) were skipped")
        return None
    if value in NAMED_COLOURS:
        return NAMED_COLOURS[value]
    match = re.fullmatch(r"rgba?\(\s*([^,)\s]+)[,\s]+([^,)\s]+)[,\s]+([^,)\s/]+)", value)
    try:
        if match:
            channels = []
            for part in match.groups():
                channels.append(round(float(part[:-1]) * 2.55) if part.endswith("%") else round(float(part)))
            return "#%02x%02x%02x" % tuple(min(max(c, 0), 255) for c in channels)
        return normalise_hex(value)
    except ValueError:
        collector.note(f"colour not read: {value!r}")
        return None


def parse_alpha(value) -> float:
    """An opacity as 0…1: '0.3' or '30%'; anything unreadable counts as 1 (opaque)."""
    text = (value or "").strip()
    try:
        alpha = float(text[:-1]) / 100 if text.endswith("%") else float(text) if text else 1.0
    except ValueError:
        return 1.0
    return min(max(alpha, 0.0), 1.0)


def svg_scale(root, sheet_mm, collector) -> dict:
    """Sheet size and mm per user unit: from width/height with a physical unit, else --sheet-mm, else unknown.

    With a viewBox the width (and the height, or the viewBox aspect) in mm, cm, in or pt gives the scale. Without
    a viewBox the user unit is one CSS pixel (25.4/96 mm), so a width in mm is a defined size. A width in px or
    without unit is no physical size: CSS pixels are not paper.
    """
    view_box = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", root.get("viewBox", ""))]
    width, height = parse_length(root.get("width")), parse_length(root.get("height"))

    def millimetres(length):
        return length[0] * PHYSICAL_UNITS_MM[length[1]] if length and length[1] in PHYSICAL_UNITS_MM else None

    w_mm, h_mm = millimetres(width), millimetres(height)
    info = {"width_user": None, "height_user": None, "units": "user", "mm_per_unit": None,
            "width_mm": None, "height_mm": None}
    if len(view_box) == 4 and view_box[2] > 0 and view_box[3] > 0:
        info.update(width_user=view_box[2], height_user=view_box[3])
        if w_mm is None and h_mm is not None:
            w_mm = h_mm * view_box[2] / view_box[3]
        elif h_mm is None and w_mm is not None:
            h_mm = w_mm * view_box[3] / view_box[2]
        elif w_mm is not None and abs(h_mm / view_box[3] - w_mm / view_box[2]) > 0.01 * w_mm / view_box[2]:
            collector.note("width and height give different scales (preserveAspectRatio?): the width is used")
        if w_mm is not None:
            if sheet_mm:
                collector.note("--sheet-mm ignored: the file has a physical size")
            info.update(units="mm", mm_per_unit=w_mm / view_box[2], width_mm=w_mm, height_mm=h_mm)
        elif sheet_mm:
            info.update(units="mm", mm_per_unit=sheet_mm[0] / view_box[2], width_mm=sheet_mm[0],
                        height_mm=sheet_mm[1])
            if abs(sheet_mm[1] / view_box[3] - sheet_mm[0] / view_box[2]) > 0.01 * sheet_mm[0] / view_box[2]:
                collector.note("--sheet-mm has a different aspect ratio than the viewBox: the width is used")
        else:
            collector.note("no physical size: give --sheet-mm WxH (widths are reported in user units)")
    elif w_mm is not None:                       # no viewBox: one user unit is one CSS pixel
        info.update(units="mm", mm_per_unit=PX_MM, width_user=w_mm / PX_MM, width_mm=w_mm,
                    height_user=h_mm / PX_MM if h_mm is not None else None, height_mm=h_mm)
        if sheet_mm:
            collector.note("--sheet-mm ignored: the file has a physical size")
    elif width and width[1] in ("", "px") and width[0] > 0:       # the pixel size is the extent of the user units
        height_user = height[0] if height and height[1] in ("", "px") else None
        info.update(width_user=width[0], height_user=height_user)
        if sheet_mm:
            info.update(units="mm", mm_per_unit=sheet_mm[0] / width[0], width_mm=sheet_mm[0], height_mm=sheet_mm[1])
            if height_user and abs(sheet_mm[1] / height_user - sheet_mm[0] / width[0]) > 0.01 * sheet_mm[0] / width[0]:
                collector.note("--sheet-mm has a different aspect ratio than the width and height: the width is used")
        else:
            collector.note("no physical size: give --sheet-mm WxH (widths are reported in user units)")
    else:
        collector.note("no viewBox and no size: the user units are unknown, widths stay in user units"
                       + ("; --sheet-mm ignored" if sheet_mm else ""))
    return info


def read_svg(path: str, sheet_mm, collector: Collector) -> dict:
    root = ET.parse(path).getroot()
    info = svg_scale(root, sheet_mm, collector)
    mm_per_unit = info["mm_per_unit"]
    rules = parse_class_rules(root, collector)
    refs: dict = {}                         # numbered over the whole document, before anything is skipped
    counters: dict[str, int] = {}
    for el in root.iter():
        tag = local(el.tag)
        counters[tag] = counters.get(tag, 0) + 1
        refs[el] = el.get("id") or f"{tag}#{counters[tag]}"

    def style_of(el, inherited: dict) -> tuple[dict, bool]:
        """The element's computed style, and whether it is display:none."""
        own = {name: el.get(name) for name in (*INHERITED, "display", "opacity") if el.get(name) is not None}
        for cls in (el.get("class") or "").split():
            own.update({k: v for k, v in rules.get(cls, {}).items()})
        own.update(parse_declarations(el.get("style") or ""))
        return {**inherited, **own}, own.get("display") == "none"

    by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
    unresolved: list[str] = []

    def walk(el, inherited: dict, matrix: tuple, alpha: float = 1.0, via: str = None, active: frozenset = frozenset()):
        """Draw el and its children. `alpha` is the product of the group opacities above; `via` the reference of
        the <use> the element is drawn through (its instances are named after it); `active` the ids being
        expanded through <use>, the recursion guard."""
        tag = local(el.tag)
        if tag in SKIPPED_CONTAINERS:
            return
        style, hidden = style_of(el, inherited)
        if hidden:
            return
        matrix = multiply(matrix, parse_transform(el.get("transform")))
        alpha *= parse_alpha(style.get("opacity")) if "opacity" in style else 1.0
        ref = via or refs[el]
        if tag == "use":
            use(el, style, matrix, alpha, ref, active)
            return
        scale, non_uniform = uniform_scale(matrix)
        if tag in SHAPES:
            shape(style, scale, non_uniform, tag, ref, alpha)
        elif tag in TEXTS and (el.text or "").strip():
            text(style, scale, non_uniform, ref, alpha)
        for child in el:
            walk(child, {k: style[k] for k in INHERITED if k in style}, matrix, alpha, via, active)

    def use(el, style, matrix, alpha, ref, active):
        """Follow <use href="#id">: the referenced element (for a <symbol>, its children) is drawn with the use's
        style inherited and its transform composed with translate(x, y)."""
        href = (el.get("href") or el.get(XLINK_HREF) or "").strip()
        target = by_id.get(href[1:]) if href.startswith("#") else None
        if target is None:
            unresolved.append(href or "(no href)")
            return
        if href[1:] in active:
            collector.note(f"recursive <use> of {href} stopped")
            return
        x, y = use_offset(el)
        matrix = multiply(matrix, (1.0, 0.0, 0.0, 1.0, x, y))
        inherited = {k: style[k] for k in INHERITED if k in style}
        active = active | {href[1:]}
        if local(target.tag) != "symbol":
            walk(target, inherited, matrix, alpha, ref, active)
            return
        own, hidden = style_of(target, inherited)
        if hidden:
            return
        alpha *= parse_alpha(own.get("opacity")) if "opacity" in own else 1.0       # the symbol's own opacity
        matrix = multiply(matrix, symbol_viewport(target, el))
        for child in target:
            walk(child, {k: own[k] for k in INHERITED if k in own}, matrix, alpha, ref, active)

    def symbol_viewport(symbol, use_el) -> tuple:
        """The viewBox of a <symbol> fitted into the use's width and height (preserveAspectRatio "none" stretches,
        anything else scales uniformly); the identity without a viewBox or a size."""
        box = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", symbol.get("viewBox", ""))]
        width, height = parse_length(use_el.get("width")), parse_length(use_el.get("height"))
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if not (width and height and width[1] in ("", "px") and height[1] in ("", "px")):
            collector.note("a <symbol> with a viewBox drawn by a <use> without width and height: "
                           "its contents are taken at scale 1")
            return (1.0, 0.0, 0.0, 1.0, -box[0], -box[1])
        sx, sy = width[0] / box[2], height[0] / box[3]
        if (symbol.get("preserveAspectRatio") or "").split()[:1] != ["none"]:
            sx = sy = min(sx, sy)
        return (sx, 0.0, 0.0, sy, -box[0] * sx, -box[1] * sy)

    def opacity(alpha, style, name):
        value = round(alpha * parse_alpha(style.get(name)), 3)
        if value < 1:
            collector.note("some colours are drawn with opacity below 1 (see `opacity`): the hex is the paint as "
                           "given, on paper it looks lighter")
        return value

    def shape(style, scale, non_uniform, tag, ref, alpha):
        fill = parse_paint(style.get("fill", "#000000"), collector) if tag != "line" else None
        if fill:
            a = opacity(alpha, style, "fill-opacity")
            collector.add("fills", (fill, a), {"hex": fill, "cmyk": None, "opacity": a}, ref)
        stroke = parse_paint(style.get("stroke", "none"), collector)
        width = parse_length(style.get("stroke-width", "1"))
        if stroke and not (width and width[1] in ("", *CSS_PX_PER_UNIT)):
            collector.note(f"stroke width not read: {style.get('stroke-width')!r} (only plain lengths)")
        elif stroke:
            if non_uniform:
                collector.note("non-uniform scale in a transform: stroke widths use sqrt(|det|)")
            user = width[0] * CSS_PX_PER_UNIT.get(width[1], 1.0) * scale     # as for font sizes: CSS units are px
            if user > 0:
                a = opacity(alpha, style, "stroke-opacity")
                if mm_per_unit is not None:
                    mm = round(user * mm_per_unit, 2)
                    collector.add("strokes", (stroke, mm, None, a), {"hex": stroke, "cmyk": None, "width_mm": mm,
                                                                     "width_user": None, "opacity": a}, ref)
                else:
                    user = round(user, 2)
                    collector.add("strokes", (stroke, None, user, a), {"hex": stroke, "cmyk": None, "width_mm": None,
                                                                       "width_user": user, "opacity": a}, ref)

    def text(style, scale, non_uniform, ref, alpha):
        colour = parse_paint(style.get("fill", "#000000"), collector)
        if not colour:
            return
        family = (style.get("font-family") or "").split(",")[0].strip().strip("'\"") or None
        size = parse_length(style.get("font-size"))
        size_pt = size_user = None
        if size and size[1] in ("", *CSS_PX_PER_UNIT):
            if non_uniform:
                collector.note("non-uniform scale in a transform: font sizes use sqrt(|det|)")
            user = size[0] * CSS_PX_PER_UNIT.get(size[1], 1.0) * scale
            if mm_per_unit is not None:
                size_pt = round(user * mm_per_unit * PT_PER_MM, 1)
            else:
                size_user = round(user, 1)
        elif style.get("font-size"):
            collector.note(f"font size not read: {style['font-size']!r} (only plain lengths)")
        a = opacity(alpha, style, "fill-opacity")
        collector.add("type", (family, size_pt, size_user, colour, a),
                      {"family": family, "size_pt": size_pt, "size_user": size_user, "hex": colour, "cmyk": None,
                       "opacity": a}, ref)

    walk(root, {}, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    if unresolved:
        collector.note(f"{len(unresolved)} <use> element(s) not followed, their href points nowhere "
                       f"({', '.join(sorted(set(unresolved))[:5])}): what they draw is missing")
    return info


# ---------------------------------------------------------------- PDF

def pdf_name(obj):
    """The text of a PDF name object (pdfminer PSLiteral); '#20' is already decoded to a space."""
    name = getattr(obj, "name", obj)
    return name.decode("latin-1") if isinstance(name, bytes) else str(name)


def read_colour_spaces(page, collector: Collector) -> list[dict]:
    """Separation and DeviceN colour spaces of the page and of the forms it draws, with their full-tint alternate.

    Alpha below 1 in an ExtGState (ca for fills, CA for strokes) of the same resources gives a note: pdfminer does
    not track it per object.

    A Type 2 tint transform is C0 + t^N (C1 - C0); at full tint that is C1. The entry keeps C0 and N to give the
    hex of a partial tint.
    """
    from pdfminer.pdftypes import resolve1
    found: dict[str, dict] = {}
    seen: set = set()
    alphas: set = set()

    def visit(resources):
        resources = resolve1(resources)
        if not isinstance(resources, dict) or id(resources) in seen:
            return
        seen.add(id(resources))
        for cs in (resolve1(resources.get("ColorSpace")) or {}).values():
            describe(resolve1(cs))
        for state in (resolve1(resources.get("ExtGState")) or {}).values():
            state = resolve1(state)
            for key in ("ca", "CA"):
                value = resolve1(state.get(key)) if isinstance(state, dict) else None
                if isinstance(value, (int, float)) and value < 1:
                    alphas.add(round(float(value), 3))
        for xobject in (resolve1(resources.get("XObject")) or {}).values():
            xobject = resolve1(xobject)
            if hasattr(xobject, "attrs") and pdf_name(resolve1(xobject.attrs.get("Subtype"))) == "Form":
                visit(xobject.attrs.get("Resources"))

    def describe(cs):
        if not isinstance(cs, list) or len(cs) < 4 or pdf_name(resolve1(cs[0])) not in ("Separation", "DeviceN"):
            return
        names = resolve1(cs[1])
        components = len(names) if isinstance(names, list) else 1
        name = " + ".join(pdf_name(resolve1(n)) for n in names) if isinstance(names, list) else pdf_name(names)
        if name in found:
            return
        alternate_cmyk, c0, n, why = None, [0.0] * 4, 1.0, None
        alternate = resolve1(cs[2])
        function = resolve1(cs[3])
        function = function.attrs if hasattr(function, "attrs") else function
        c1 = resolve1(function.get("C1")) if isinstance(function, dict) else None
        if pdf_name(alternate) != "DeviceCMYK":
            why = f"alternate space is {pdf_name(alternate) if not isinstance(alternate, list) else 'not DeviceCMYK'}"
        elif not (isinstance(function, dict) and resolve1(function.get("FunctionType")) == 2 and c1):
            why = "tint transform is not a plain exponential function with C1"
        elif components != 1 or len(c1) != 4:
            why = "tint transform does not give four CMYK values for one tint"
        else:
            alternate_cmyk = [round(float(resolve1(v)), 4) for v in c1]
            c0_raw = resolve1(function.get("C0"))
            c0 = [float(resolve1(v)) for v in c0_raw] if c0_raw and len(c0_raw) == 4 else c0
            n = float(resolve1(function.get("N", 1)))
            if any(c0) or n != 1:
                collector.note(f"spot colour {name}: the tint transform has C0 other than 0 or N other than 1, "
                               "the hex of a tint follows the function")
        if why:
            collector.note(f"spot colour {name}: alternate CMYK not read ({why})")
        found[name] = {"name": name, "alternate_cmyk": alternate_cmyk, "components": components, "c0": c0, "n": n}

    visit(page.page_obj.resources)
    if alphas:
        collector.note("the page uses transparency (ExtGState ca/CA " + ", ".join(f"{a:g}" for a in sorted(alphas))
                       + "): opacity is not read per object, a colour may look lighter on paper than its hex")
    return list(found.values())


@contextlib.contextmanager
def colour_spaces_on_paths():
    """While pdfplumber interprets a page, copy the graphics state's colour spaces onto every path it paints.

    pdfminer knows the colour space at paint time (gstate.ncs, gstate.scs) but exposes it only on characters;
    pdfplumber copies `ncs`/`scs` onto any object that has them. So a rectangle drawn in DeviceGray beside a
    separation is not mistaken for a tint. The patch lives only inside the `with` and is undone in `finally`.
    Without the expected pdfminer internals nothing is patched and read_pdf falls back to a note.
    """
    try:
        from pdfminer.converter import PDFLayoutAnalyzer
        original = PDFLayoutAnalyzer.paint_path
    except (ImportError, AttributeError):
        yield
        return

    def paint_path(self, gstate, *args, **kwargs):
        objs = getattr(getattr(self, "cur_item", None), "_objs", None)
        before = len(objs) if isinstance(objs, list) else None
        original(self, gstate, *args, **kwargs)
        if before is not None:
            for item in objs[before:]:
                item.ncs = getattr(gstate, "ncs", None)
                item.scs = getattr(gstate, "scs", None)
                if item.ncs is None:
                    del item.ncs
                if item.scs is None:
                    del item.scs

    PDFLayoutAnalyzer.paint_path = paint_path
    try:
        yield
    finally:
        PDFLayoutAnalyzer.paint_path = original


def read_pdf(path: str, page_number: int, collector: Collector) -> dict:
    try:
        import pdfplumber
    except ImportError:
        print("PDF needs pdfplumber (make deps-vector)", file=sys.stderr)
        sys.exit(2)
    try:
        from pdfplumber.utils.exceptions import MalformedPDFException, PdfminerException
        read_errors: tuple = (PdfminerException, MalformedPDFException)
    except ImportError:                     # a pdfplumber without these classes: its errors are not caught
        read_errors = ()
    try:
        with pdfplumber.open(path) as pdf, colour_spaces_on_paths():
            if not 1 <= page_number <= len(pdf.pages):
                fail(f"{os.path.basename(path)} has {len(pdf.pages)} page(s), not page {page_number}")
            page = pdf.pages[page_number - 1]
            page.objects          # interpret the page now, while the colour-space patch is active
            return read_pdf_page(page, page_number, collector)
    except read_errors as e:
        fail(f"cannot read {os.path.basename(path)} as a PDF ({str(e).splitlines()[0] if str(e) else 'unreadable'})")


def read_pdf_page(page, page_number: int, collector: Collector) -> dict:
    spaces = read_colour_spaces(page, collector)
    single = [s for s in spaces if s["components"] == 1]
    candidates = [s for s in single if s["name"] not in ("All", "None")]    # not inks of their own
    if any(s["components"] > 1 for s in spaces):
        collector.note("DeviceN colour space on the page: colours with 3 or 4 components may be DeviceN, "
                       "not RGB or CMYK")

    def spot_hex(spot, tint):
        if not spot["alternate_cmyk"]:
            return None
        return naive_cmyk_hex([a + tint ** spot["n"] * (b - a) for a, b in zip(spot["c0"], spot["alternate_cmyk"])])

    def colour(value, ncs=None):
        """{'hex', 'cmyk'[, 'spot', 'tint']} or None. `ncs` is the colour space family when pdfminer gave it."""
        if isinstance(value, (int, float)):
            value = (value,)
        if not isinstance(value, (tuple, list)) or not value or not all(isinstance(v, (int, float)) for v in value):
            if value:
                collector.note("pattern or unsupported colour skipped")
            return None
        if len(value) == 4:
            cmyk = [float(v) for v in value]
            return {"hex": naive_cmyk_hex(cmyk), "cmyk": cmyk, "opacity": None}
        if len(value) == 3:
            return {"hex": "#%02x%02x%02x" % tuple(round(255 * min(max(v, 0), 1)) for v in value), "cmyk": None,
                    "opacity": None}
        if len(value) != 1:
            collector.note(f"colour with {len(value)} components skipped")
            return None
        tint = round(float(value[0]), 2)
        if ncs is None and single:
            collector.note("colour space of a rectangle or line unknown (pdfminer internals changed?): "
                           "one-component colours are read as tints, a plain grey would be misread")
        if ncs in ("Separation", "DeviceN") or (ncs is None and single):
            if len(candidates) == 1:
                spot = candidates[0]
                return {"hex": spot_hex(spot, tint), "cmyk": None, "spot": spot["name"], "tint": tint, "opacity": None}
            names = [s["name"] for s in candidates]
            collector.note("tint without a known separation: "
                           + ("one of " + ", ".join(names) if names else "the page resources name no separation"))
            return {"hex": None, "cmyk": None, "spot": None, "tint": tint, "opacity": None}
        return {"hex": grey_hex(value[0]), "cmyk": None, "opacity": None}

    def key(c):
        return (c["hex"], tuple(c["cmyk"]) if c["cmyk"] else None, c.get("spot"), c.get("tint"))

    for kind, objects in (("rect", page.rects), ("curve", page.curves), ("line", page.lines)):
        for n, obj in enumerate(objects, start=1):
            ref = f"p{page_number}:{kind}#{n}"
            if obj.get("fill"):
                c = colour(obj.get("non_stroking_color"), obj.get("ncs"))
                if c:
                    collector.add("fills", key(c), c, ref)
            if obj.get("stroke"):
                c = colour(obj.get("stroking_color"), obj.get("scs"))
                width = round((obj.get("linewidth") or 0) / PT_PER_MM, 2)
                if c and width > 0:
                    collector.add("strokes", key(c) + (width,), dict(c, width_mm=width, width_user=None), ref)
    for n, char in enumerate(page.chars, start=1):
        c = colour(char.get("non_stroking_color"), char.get("ncs"))
        if not c:
            continue
        family = re.sub(r"^[A-Z]{6}\+", "", char.get("fontname") or "")
        size = round(float(char.get("size") or 0), 1)
        entry = {"family": family, "size_pt": size, "size_user": None, **c}
        collector.add("type", (family, size) + key(c), entry, f"p{page_number}:char#{n}")
    return {"width_user": float(page.width), "height_user": float(page.height), "units": "mm",
            "mm_per_unit": 1 / PT_PER_MM, "width_mm": round(float(page.width) / PT_PER_MM, 1),
            "height_mm": round(float(page.height) / PT_PER_MM, 1),
            "spot_colours": [{"name": s["name"], "alternate_cmyk": s["alternate_cmyk"]} for s in spaces]}


# ---------------------------------------------------------------- output

def table(headers: list[str], rows: list[list]) -> str:
    def cell(v):
        return "" if v is None else str(v).replace("|", "\\|")
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def markdown(result: dict) -> str:
    size = (f"{result['width_mm']} x {result['height_mm']} mm" if result["width_mm"]
            else f"{result['width_user']} x {result['height_user']} user units")
    parts = [f"# Vector values: {result['file']}", "", f"{result['kind'].upper()}, units: {result['units']}, "
             f"sheet {size}"]
    if result["notes"]:
        parts += ["", "Notes:", ""] + [f"- {n}" for n in result["notes"]]
    if result.get("spot_colours"):
        parts += ["", "## Spot colours", "", table(["name", "alternate CMYK (full tint)"],
                                                    [[s["name"], s["alternate_cmyk"]] for s in result["spot_colours"]])]
    parts += ["", "## Fills", "", table(["hex", "cmyk", "spot", "tint", "opacity", "count", "examples"],
                                        [[f["hex"], f["cmyk"], f.get("spot"), f.get("tint"), f.get("opacity"),
                                          f["count"], ", ".join(f["examples"])] for f in result["fills"]])]
    parts += ["", "## Strokes", "", table(["hex", "cmyk", "width mm", "width user", "opacity", "count", "examples"],
                                          [[s["hex"], s["cmyk"], s["width_mm"], s["width_user"], s.get("opacity"),
                                            s["count"], ", ".join(s["examples"])] for s in result["strokes"]])]
    parts += ["", "## Type", "", table(["family", "size pt", "size user", "hex", "cmyk", "opacity", "count",
                                        "examples"],
                                       [[t["family"], t["size_pt"], t["size_user"], t["hex"], t["cmyk"],
                                         t.get("opacity"), t["count"], ", ".join(t["examples"])]
                                        for t in result["type"]])]
    return "\n".join(parts) + "\n"


def parse_sheet(text: str):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*", text)
    if not match:
        raise argparse.ArgumentTypeError("expected WxH in mm, e.g. 420x297")
    return float(match.group(1)), float(match.group(2))


def main():
    ap = argparse.ArgumentParser(description="Read fills, strokes and type from a vector PDF or an SVG map.")
    ap.add_argument("file", help=".pdf or .svg")
    ap.add_argument("--out", required=True, help="output folder: vector.json and vector.md")
    ap.add_argument("--sheet-mm", type=parse_sheet, metavar="WxH",
                    help="sheet size in mm for an SVG without physical width/height, e.g. 420x297")
    ap.add_argument("--page", type=int, default=1, help="PDF page, counted from 1 (default 1)")
    args = ap.parse_args()

    if not os.path.isfile(args.file):
        fail(f"no such file: {args.file}")
    kind = os.path.splitext(args.file)[1].lower().lstrip(".")
    if kind not in ("pdf", "svg"):
        fail("expected a .pdf or .svg file")
    collector = Collector()
    try:
        info = read_pdf(args.file, args.page, collector) if kind == "pdf" else read_svg(args.file, args.sheet_mm,
                                                                                        collector)
    except ET.ParseError as e:
        fail(f"not valid SVG/XML: {e}")
    if kind == "pdf" and args.sheet_mm:
        collector.note("--sheet-mm ignored: a PDF knows its page size")
    if kind == "pdf" and info["spot_colours"]:
        collector.note("hex of a spot colour is the naive CMYK of its tint transform, C0 + tint^N (C1 - C0)")
    if kind == "pdf" and any(f["cmyk"] for f in collector.tables["fills"].values()):
        collector.note("hex of CMYK colours is naive (no ICC profile)")
    result = {"file": os.path.basename(args.file), "kind": kind, **info, "notes": collector.notes,
              "fills": collector.sorted("fills"), "strokes": collector.sorted("strokes"),
              "type": collector.sorted("type")}
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "vector.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(args.out, "vector.md"), "w", encoding="utf-8") as f:
        f.write(markdown(result))
    print(f"→ {os.path.join(args.out, 'vector.json')}: {len(result['fills'])} fills, {len(result['strokes'])} "
          f"strokes, {len(result['type'])} type styles")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
