#!/usr/bin/env python3
"""Design-system files from tokens.json (DTCG): the list-format tokens the "Design System"
artifact type reads, plus the standard specimens as preview.html.

Needs: Python 3, numpy.

    python3 build_specimens.py tokens.json --out ds/project [--group Map] [--board assets/reference-board.jpg]

Writes under --out:
  tokens.json                              list format of the artifact type (color.themes + tokens,
                                           type, radius, print-size). A generated VIEW of the DTCG
                                           source — the source itself goes to tools/tokens.json.
  components/Palette/preview.html          palette with status and evidence
  components/Roles/preview.html            role → palette tone
  components/LineSymbols/preview.html      every line symbol: reading size (1:1 mm) + 4×, stack labelled
  components/AreaSymbols/preview.html      every area symbol as a field
  components/PointSymbols/preview.html     every point symbol 1:1 and 4×
  components/TypeRoles/preview.html        every typography role with its sample and source note
  components/Legend/preview.html           a map key built from the symbol catalogue, reading size
  components/SourceReference/preview.html  only with --board: the reference board (path relative to --out)
  components/<Name>/README.md              one-line guideline each
  --single-page FILE                       all components (generated and hand-written) on one
                                           self-contained page, images inlined — for a plain
                                           artifact or a local look when no Design System type exists

Only the design system is shown; the "source" group stays in tools/tokens.json and the report.
Colour token names equal the CSS names build_tokens.py writes (palette-violet, role-map-water), so
previews and generated CSS share one vocabulary. Colours in previews are var(--name, #hex), so they
also render outside the artifact. The previews show type at its print size in pt and tracking in em,
as designed — not converted to px. The type view in project/tokens.json is what the page can read:
one family and one group per typeface, the screen size of the DTCG token in px, and the print size
in pt in each style's usage note. Not generated (write per system, see SKILL.md stage 6): README.md,
MapFragment, SheetLayout, Cover, bundle.css, design-system.json.

For a Ruby reader: the HTML is built from f-strings the way you would build it from heredocs with
#{} interpolation; html.escape is ERB::Util.html_escape.
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_tokens import Tokens, ext, groups_with, css_name, expand_casing  # noqa: E402

FOOT = "</div>\n"
SWATCH_BORDER = "border:1px solid color-mix(in oklab, currentColor 20%, transparent)"


# ---------------------------------------------------------------- small helpers

def var(T: Tokens, ref: str) -> str:
    """'{role.map.water}' → 'var(--role-map-water, #hex)'."""
    name = ref.strip("{}")
    return f"var(--{css_name(name)}, {T.resolve(ref)[1]})"


def short(ref: str) -> str:
    """'{role.map.water}' → 'map.water'."""
    return ref.strip("{}").removeprefix("role.")


def size_text(T: Tokens, value) -> str:
    """'0.35' → '0.35'; '{size.stroke.thin}' → 'thin 0.35' (the step name, then its value).

    The value is read in the step's own unit, so a pt step ('{size.type.xs}' → 'xs 6.5') is no error.
    """
    if isinstance(value, str) and value.startswith("{"):
        target = T.chain(value)[-1:]                   # [] for an unknown alias: T.number reports it
        unit = ext(T.flat[target[0]]).get("unit", "mm") if target else "mm"
        return f"{value.strip('{}').split('.')[-1]} {T.number(value, unit)}"
    return str(value)


def family_stack(value: dict) -> str:
    """CSS font-family stack of a typography token: '"Source Sans 3", "Source Sans Pro", sans-serif'."""
    return ", ".join(f'"{f}"' if " " in f else f for f in family_list(value))


def typography_value_of(typography: dict, family: str) -> dict:
    """The $value of the first typography token whose family key is `family`."""
    return next(t["$value"] for t in typography.values() if family_key(t["$value"]) == family)


def family_key(value: dict) -> str:
    """Key of a type family in the artifact's tokens.json: the first family as a slug ('source-sans-3')."""
    return re.sub(r"[^a-z0-9]+", "-", family_list(value)[0].lower()).strip("-") or "sans"


def family_list(value: dict) -> list:
    families = value["fontFamily"]
    return families if isinstance(families, list) else [families]


def oklch_text(T: Tokens, path: str) -> str:
    """'oklch(0.36 0.048 289)' of a palette tone, following aliases into the source."""
    for name in T.chain(path):
        value = T.flat[name]["$value"]
        if isinstance(value, dict) and value.get("components"):
            c = value["components"]
            return f"oklch({c[0]} {c[1]} {c[2]})"
    return T.resolve(path)[1]


def header(group: str, height: int, subtitle: str) -> str:
    return (f'<!-- @dsCard group="{group}" height={height} subtitle="{html.escape(subtitle)}" -->\n'
            '<div class="sp">\n<style>\n'
            '.sp{font:13px/1.45 var(--font-list, var(--font-ui, system-ui, sans-serif));color:var(--role-text-primary,#333);padding:14px 16px}\n'
            '.sp .row{display:grid;grid-template-columns:150px 1fr 220px;gap:14px;align-items:center;padding:7px 0;border-top:1px solid color-mix(in oklab, currentColor 15%, transparent)}\n'
            '.sp .row:first-of-type{border-top:0}\n.sp .n{font-weight:600}\n.sp .m{font-size:11.5px;opacity:.78}\n'
            '.sp .st{display:inline-block;font-size:10.5px;padding:0 5px;border:1px solid currentColor;margin-left:6px;opacity:.75}\n'
            '.sp svg{display:block;overflow:visible}\n</style>\n')


def write(out: str, name: str, content: str, readme: str) -> None:
    folder = os.path.join(out, "components", name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "preview.html"), "w") as f:
        f.write(content)
    with open(os.path.join(folder, "README.md"), "w") as f:
        f.write(readme.strip() + "\n")


# ---------------------------------------------------------------- symbol drawings (SVG in mm)

def line_svg(T: Tokens, layers: list, length_mm: float, factor: float) -> str:
    layers = expand_casing(T, layers)
    width = length_mm * factor
    thickest = 0.0
    for layer in layers:
        thickest = max(thickest, T.number(layer.get("width", 0)), T.number(layer.get("tick", {}).get("length", 0)))
    height = thickest * factor + 6
    y = height / 2
    out = [f'<svg width="{width:.1f}mm" height="{height:.1f}mm" viewBox="0 0 {width:.2f} {height:.2f}">']
    for layer in layers:
        kind = layer.get("kind", "line")
        if kind == "line":
            dash = ""
            if layer.get("dash"):
                dash = ' stroke-dasharray="' + " ".join(str(T.number(d) * factor) for d in layer["dash"]) + '"'
            cap = {"flat": "butt", "round": "round", "square": "square"}.get(layer.get("cap", "flat"), "butt")
            out.append(f'<line x1="0" y1="{y}" x2="{width:.2f}" y2="{y}" stroke="{var(T, layer["color"])}" '
                       f'stroke-width="{T.number(layer["width"]) * factor:.3f}" stroke-linecap="{cap}"{dash}/>')
        elif kind == "ticks":
            tick = layer["tick"]
            half = T.number(tick["length"]) * factor / 2
            interval = T.number(layer["interval"]) * factor
            x = interval / 2
            while x < width:
                out.append(f'<line x1="{x:.2f}" y1="{y - half:.2f}" x2="{x:.2f}" y2="{y + half:.2f}" '
                           f'stroke="{var(T, tick["color"])}" stroke-width="{T.number(tick["width"]) * factor:.3f}"/>')
                x += interval
    out.append("</svg>")
    return "".join(out)


def point_svg(T: Tokens, layers: list, factor: float) -> str:
    biggest = max(T.number(layer.get("size", 0)) for layer in layers) * factor + 1
    out = [f'<svg width="{biggest:.2f}mm" height="{biggest:.2f}mm" viewBox="{-biggest / 2:.2f} {-biggest / 2:.2f} {biggest:.2f} {biggest:.2f}">']
    for layer in layers:
        r = T.number(layer["size"]) * factor / 2
        fill = var(T, layer["color"])
        stroke = ""
        if layer.get("outline"):
            stroke = f' stroke="{var(T, layer["outline"])}" stroke-width="{T.number(layer.get("outlineWidth", .2)) * factor:.3f}"'
        shape = layer.get("shape", "circle")
        if shape == "square":
            out.append(f'<rect x="{-r:.3f}" y="{-r:.3f}" width="{2 * r:.3f}" height="{2 * r:.3f}" fill="{fill}"{stroke}/>')
        elif shape == "diamond":
            out.append(f'<rect x="{-r * .7:.3f}" y="{-r * .7:.3f}" width="{1.4 * r:.3f}" height="{1.4 * r:.3f}" transform="rotate(45)" fill="{fill}"{stroke}/>')
        elif shape == "triangle":
            out.append(f'<polygon points="0,{-r:.3f} {r * .87:.3f},{r * .5:.3f} {-r * .87:.3f},{r * .5:.3f}" fill="{fill}"{stroke}/>')
        else:
            out.append(f'<circle r="{r:.3f}" fill="{fill}"{stroke}/>')
        if layer.get("label"):          # the content: a digit, "i", "P"
            colour = var(T, layer["labelColor"]) if layer.get("labelColor") else "#fff"
            size = T.number(layer["labelSize"]) * factor if layer.get("labelSize") else 1.4 * r
            font = html.escape(layer.get("labelFont", "sans-serif"), quote=True)
            out.append(f'<text x="0" y="0" text-anchor="middle" dominant-baseline="central" font-family="{font}" '
                       f'font-weight="700" font-size="{size:.3f}" fill="{colour}">{html.escape(str(layer["label"]))}</text>')
    out.append("</svg>")
    return "".join(out)


def area_svg(T: Tokens, layers: list, symbol_id: str, width: float = 40, height: float = 16) -> str:
    out = [f'<svg width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">']
    for index, layer in enumerate(layers):
        if layer["kind"] == "fill":
            stroke = ""
            if layer.get("outline"):
                stroke = f' stroke="{var(T, layer["outline"])}" stroke-width="{T.number(layer.get("outlineWidth", .15))}"'
            out.append(f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="{var(T, layer["color"])}"{stroke}/>')
        elif layer["kind"] == "hatch":
            # QGIS LinePatternFill: 0° horizontal, 90° vertical, counter-clockwise. SVG turns clockwise
            # (y points down), so a horizontal line turned by minus the angle.
            pattern = f"p{symbol_id}{index}"
            spacing = T.number(layer.get("spacing", 1.5))
            out.append(f'<defs><pattern id="{pattern}" width="{spacing}" height="{spacing}" patternUnits="userSpaceOnUse" '
                       f'patternTransform="rotate({-float(layer.get("angle", 45)):g})"><line x1="0" y1="{spacing / 2:g}" x2="{spacing}" y2="{spacing / 2:g}" '
                       f'stroke="{var(T, layer["color"])}" stroke-width="{T.number(layer.get("width", .15))}"/></pattern></defs>'
                       f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="url(#{pattern})"/>')
    out.append("</svg>")
    return "".join(out)


def layer_text(T: Tokens, layers: list) -> str:
    """Human-readable stack: '2.0 mm map.street-casing · 1.8 mm map.street (bottom → top)'."""
    parts = []
    for layer in layers:
        kind = layer.get("kind", "line")
        colour = short(layer.get("color", ""))
        if kind == "casing":
            parts.append(f'casing {size_text(T, layer["width"])} mm per side {colour}')
        elif kind == "line":
            text = f'{size_text(T, layer["width"])} mm {colour}'
            if layer.get("dash"):
                text += " dash " + "/".join(size_text(T, d) for d in layer["dash"])
            parts.append(text)
        elif kind == "marker":
            text = f'{layer.get("shape", "circle")} {size_text(T, layer["size"])} mm {colour}'
            if layer.get("label"):
                text += f' label "{html.escape(str(layer["label"]))}" {short(layer.get("labelColor", "white"))}'
            parts.append(text)
        elif kind == "fill":
            text = f"fill {colour}"
            if layer.get("outline"):
                text += f', outline {short(layer["outline"])} {size_text(T, layer.get("outlineWidth", .15))} mm'
            parts.append(text)
        elif kind == "hatch":
            parts.append(f'hatch {layer.get("angle", 45)}° / {size_text(T, layer.get("spacing", 1.5))} mm {colour}')
        elif kind == "ticks":
            parts.append(f'tick {size_text(T, layer["tick"]["length"])} mm every {size_text(T, layer["interval"])} mm')
    return " · ".join(parts) + " <span class=m>(bottom → top)</span>"


# ---------------------------------------------------------------- list-format tokens.json

def artifact_tokens(T: Tokens, data: dict, palette: dict, roles: dict, sizes: dict, typography: dict) -> dict:
    colour_tokens = []
    for path, token in palette.items():
        e = ext(token)
        colour_tokens.append({"name": css_name(path), "value": {"print": oklch_text(T, path)},
                              "usage": f'{e.get("status")}: {e.get("evidence", "")}'[:1000]})
    for path, token in roles.items():
        target = css_name(token["$value"].strip("{}"))
        colour_tokens.append({"name": css_name(path), "value": {"print": "{" + target + "}"},
                              "usage": token.get("$description", "")[:1000]})

    # The Design System page reads type from `type.groups[].styles` only, and drops a style whose
    # fontSize is not px|rem|em|% (so never "13.5pt"); it shows at most 12 families, 12 groups and
    # 80 styles. Families are therefore keyed by font stack (one per typeface, not one per role),
    # one group per family, the size is the SCREEN size of the DTCG token (whole px) and the print
    # size in pt goes into the usage note.
    families, groups = {}, {}
    for key, token in typography.items():
        value = token["$value"]
        e = ext(token)
        family = family_key(value)
        families[family] = family_stack(value)
        size = value.get("fontSize", {})
        print_size = T.print_size(e.get("printSize")) if e.get("printSize") else ""
        style = {"name": css_name(key),
                 "fontSize": f'{size.get("value", 16)}{size.get("unit", "px")}',
                 "fontWeight": value.get("fontWeight", 400),
                 "usage": ((f'Print {print_size}. ' if print_size else "")
                           + f'{token.get("$description", "")} Colour {e.get("color", "–")}. '
                             f'Source: {e.get("source", "")} ({e.get("status", "")})')[:1000],
                 "sample": e.get("sample", "Sample 1234")}
        if isinstance(value.get("lineHeight"), (int, float)):
            style["lineHeight"] = value["lineHeight"]
        if e.get("letterSpacingEm"):
            style["letterSpacing"] = f'{e["letterSpacingEm"]}em'
        if e.get("fontStyle"):
            style["fontStyle"] = e["fontStyle"]
        groups.setdefault(family, []).append(style)
    if len(families) > 12 or len(groups) > 12 or sum(map(len, groups.values())) > 80:
        print(f"! type: {len(families)} families / {sum(map(len, groups.values()))} styles — the Design System page shows "
              "at most 12 families and groups and 80 styles; the rest is dropped there")

    print_sizes = []
    for path, token in sizes.items():
        e = ext(token)
        value = token["$value"]
        if isinstance(value, str):                     # an alias to a step, e.g. {size.stroke.thin}
            unit = ext(T.flat[T.chain(value)[-1]]).get("unit", "")
            number = T.number(value, unit)
        else:
            unit = e.get("unit", "")
            number = value
        print_sizes.append({"name": css_name(path), "value": f'{number}{unit}',
                            "usage": f'{e.get("status", "")}: {e.get("evidence", "")}'[:1000]})

    return {"name": ext(data).get("name"), "version": 1,
            "color": {"themes": [{"id": "print", "name": "Print"}], "tokens": colour_tokens},
            "type": {"fonts": [], "families": families,
                     "groups": [{"name": family_list(typography_value_of(typography, family))[0], "family": family, "styles": styles}
                                for family, styles in groups.items()]},
            "radius": {"tokens": [{"name": "radius-0", "value": "0", "usage": "Map frame, boxes, fields: square"},
                                  {"name": "radius-disc", "value": "50%", "usage": "Disc symbols"}]},
            "printsize": {"note": "Print sizes from tokens.json (DTCG); status in usage", "tokens": print_sizes}}


# ---------------------------------------------------------------- specimens

def palette_card(T: Tokens, palette: dict) -> str:
    rows = [header("Colour", 120 + 64 * len(palette), "palette with provenance")]
    for path, token in palette.items():
        e = ext(token)
        rows.append(f'<div class="row"><div class="n">{path.removeprefix("palette.")}<span class="st">{e.get("status")}</span></div>'
                    f'<div style="height:40px;background:{var(T, path)};{SWATCH_BORDER}"></div>'
                    f'<div class="m">{T.resolve(path)[1]} · {oklch_text(T, path)}<br>{html.escape(e.get("evidence", ""))[:170]}</div></div>')
    return "\n".join(rows) + FOOT


def roles_card(T: Tokens, roles: dict) -> str:
    rows = [header("Colour", 80 + 34 * len(roles), "role → palette tone")]
    for path, token in roles.items():
        rows.append(f'<div class="row" style="grid-template-columns:200px 46px 1fr"><div class="n">{path.removeprefix("role.")}</div>'
                    f'<div style="height:22px;background:{var(T, path)};{SWATCH_BORDER}"></div>'
                    f'<div class="m">→ {token["$value"].strip("{}")} · {html.escape(token.get("$description", ""))}</div></div>')
    return "\n".join(rows) + FOOT


def symbol_card(T: Tokens, symbols: list, form: str, group: str) -> str:
    chosen = [(p, g, s) for p, g, s in symbols if s["form"] == form]
    per_row = {"line": 70, "area": 76, "point": 96}[form]
    subtitle = "areas and tints" if form == "area" else "reading size 1:1 mm and 4×"
    rows = [header(group, 60 + per_row * len(chosen), subtitle)]
    for path, g, s in chosen:
        name = html.escape(g.get("$description", path[-1]))
        if form == "line":
            drawing = line_svg(T, s["layers"], 30, 1) + '<div style="height:6px"></div>' + line_svg(T, s["layers"], 12, 4)
            columns = "150px 50mm 1fr"
        elif form == "area":
            drawing = area_svg(T, s["layers"], path[-1])
            columns = "150px 42mm 1fr"
        else:
            drawing = (f'<div style="display:flex;gap:18px;align-items:center">'
                       f'{point_svg(T, s["layers"], 1)}{point_svg(T, s["layers"], 4)}</div>')
            columns = "150px 1fr 1fr"
        rows.append(f'<div class="row" style="grid-template-columns:{columns}"><div class="n">{name}</div>'
                    f'<div>{drawing}</div><div class="m">{layer_text(T, s["layers"])}</div></div>')
    return "\n".join(rows) + FOOT, len(chosen)


def type_card(T: Tokens, typography: dict, families: dict) -> str:
    rows = [header("Type", 80 + 74 * len(typography), "one role per object class")]
    for key, token in typography.items():
        value = token["$value"]
        e = ext(token)
        family = family_stack(value).replace('"', "'")
        css = (f'font-family:{family};font-weight:{value.get("fontWeight", 400)};font-size:{T.print_size(e.get("printSize", "12pt"))};'
               f'letter-spacing:{e.get("letterSpacingEm", 0)}em;text-transform:{e.get("textTransform", "none")};'
               f'font-style:{e.get("fontStyle", "normal")}')
        if e.get("color"):
            css += f';color:{var(T, e["color"])}'
        if e.get("background"):
            css += f';background:{var(T, e["background"])};padding:1px 6px;justify-self:start;align-self:center'
        rows.append(f'<div class="row" style="grid-template-columns:140px 1fr 230px"><div class="n">{key}<span class="st">{e.get("status", "")}</span></div>'
                    f'<div style="{css}">{html.escape(e.get("sample", "Sample 1234"))}</div>'
                    f'<div class="m">{html.escape(e.get("source", ""))}<br>{family_list(value)[0]} {value.get("fontWeight", 400)} · {size_text(T, e.get("printSize", ""))}</div></div>')
    return "\n".join(rows) + FOOT


def legend_card(T: Tokens, symbols: list, group: str) -> str:
    drawn = [(p, g, s) for p, g, s in symbols if s["form"] in ("line", "area", "point") and s.get("layers")]
    by_group = {}
    for item in drawn:
        by_group.setdefault(item[2].get("group", "Other"), []).append(item)
    rows = [header(group, 90 + 30 * len(drawn) + 30 * len(by_group), "reading size")]
    rows.append('<div style="display:inline-block;border:.3mm solid var(--role-text-primary,#333);padding:3mm 4mm;'
                'background:var(--role-surface-ground,#fff)"><div style="font-weight:600;margin-bottom:2mm">Legend</div>')
    for group_name, items in by_group.items():
        rows.append(f'<div style="font-size:11px;opacity:.75;margin:2mm 0 1mm">{html.escape(group_name)}</div>')
        for path, g, s in items:
            if s["form"] == "line":
                icon = line_svg(T, s["layers"], 12, 1)
            elif s["form"] == "point":
                icon = f'<div style="width:12mm;display:flex;justify-content:center">{point_svg(T, s["layers"], 1)}</div>'
            else:
                icon = area_svg(T, s["layers"], path[-1] + "k", 12, 5)
            rows.append(f'<div style="display:flex;gap:3mm;align-items:center;min-height:6mm"><div style="width:12mm">{icon}</div>'
                        f'<div style="font-size:12px">{html.escape(g.get("$description", path[-1]))}</div></div>')
    rows.append("</div>")
    return "\n".join(rows) + FOOT


def board_card(board: str) -> str:
    return (f'<!-- @dsCard group="Source" height=760 subtitle="prepared source with every measurement located" -->\n'
            f'<div style="padding:12px 16px;font:12px/1.4 var(--font-list, system-ui);color:var(--role-text-primary,#333)">'
            f'<img src="../../{html.escape(board)}" alt="Reference board: the prepared source with numbered measurement markers" '
            f'style="display:block;max-width:100%;height:auto;border:1px solid color-mix(in oklab, currentColor 20%, transparent)">'
            f'<p style="margin:8px 0 0;opacity:.8">Reference only. Numbers match the measurement log in tools/measurements/.</p></div>\n')


def single_page(out: str, listing: dict, title: str) -> str:
    """All component previews of `out` on one self-contained page: for a plain artifact (one HTML
    file, images as data URIs) when no Design System type is available, and for looking locally."""
    import base64
    import glob
    import re
    css = [":root{"]
    for token in listing["color"]["tokens"]:
        value = re.sub(r"\{(.+?)\}", r"var(--\1)", token["value"]["print"])
        css.append(f"--{token['name']}:{value};")
    for key, family in listing["type"]["families"].items():
        css.append(f"--font-{key}:{family};")
    css.append("}")
    bundle = ""
    bundle_path = os.path.join(out, "components", "bundle.css")
    if os.path.exists(bundle_path):
        with open(bundle_path) as f:
            bundle = f.read()
    sections = []
    order = ["Cover", "Palette", "Roles", "LineSymbols", "AreaSymbols", "PointSymbols", "TypeRoles", "Legend",
             "MapFragment", "SheetLayout", "SourceReference"]
    found = sorted(glob.glob(os.path.join(out, "components", "*", "preview.html")))
    names = [os.path.basename(os.path.dirname(p)) for p in found]
    names = [n for n in order if n in names] + [n for n in names if n not in order]
    for name in names:
        with open(os.path.join(out, "components", name, "preview.html")) as f:
            body = re.sub(r"^<!--\s*@dsCard.*?-->\s*", "", f.read())
        for src in re.findall(r'src="([^"]+\.(?:jpg|jpeg|png))"', body):
            image = os.path.normpath(os.path.join(out, "components", name, src))
            if os.path.exists(image):
                with open(image, "rb") as f:
                    data = base64.b64encode(f.read()).decode()
                kind = "png" if image.endswith(".png") else "jpeg"
                body = body.replace(src, f"data:image/{kind};base64,{data}")
        sections.append(f'<section id="{name}"><h2>{name}</h2>{body}</section>')
    return ("<!DOCTYPE html><html lang=en><head><meta charset=utf-8>"
            f"<title>{html.escape(title)}</title><style>{bundle}\n{''.join(css)}"
            "body{margin:0;padding:24px;background:var(--role-surface-ground,#fff);color:var(--role-text-primary,#222);"
            "font-family:var(--font-list,system-ui,sans-serif)}h1{font-weight:600}"
            "h2{font:600 13px/1 system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;opacity:.6;margin:40px 0 8px}"
            "</style></head><body>"
            f"<h1>{html.escape(title)}</h1>" + "".join(sections) + "</body></html>")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tokens")
    parser.add_argument("--out", required=True)
    parser.add_argument("--group", default="Map")
    parser.add_argument("--board", help="path of the reference board relative to --out, e.g. assets/reference-board.jpg")
    parser.add_argument("--single-page", metavar="FILE",
                        help="also write all components onto one self-contained HTML page (plain artifact, local view); "
                             "run again after the hand-written components exist")
    args = parser.parse_args()

    with open(args.tokens) as f:
        data = json.load(f)
    T = Tokens(data)
    palette = T.of_type("palette.", "color")
    roles = T.of_type("role.", "color")
    sizes = T.design("number")
    typography = {}
    for path, token in T.design("typography").items():
        typography[path.removeprefix("typography.")] = token
    symbols = []
    for path, group in groups_with(data, "symbol"):
        symbols.append((path, group, ext(group)["symbol"]))
    os.makedirs(args.out, exist_ok=True)

    listing = artifact_tokens(T, data, palette, roles, sizes, typography)
    with open(os.path.join(args.out, "tokens.json"), "w") as f:
        json.dump(listing, f, indent=2, ensure_ascii=False)

    write(args.out, "Palette", palette_card(T, palette),
          "Palette by tone, every colour with its status (measured · derived · assumed · adopted) and evidence. "
          "Maps and components never use the palette directly, only roles.")
    write(args.out, "Roles", roles_card(T, roles),
          "Roles name meanings and point at palette tones. A new map object gets a role, not a new tone.")
    lines_html, n_lines = symbol_card(T, symbols, "line", args.group)
    write(args.out, "LineSymbols", lines_html,
          "Line symbols as stacks from bottom to top, widths in mm. Top: reading size; below: four times. For QGIS: tools/qgis-symbols.xml.")
    areas_html, n_areas = symbol_card(T, symbols, "area", args.group)
    write(args.out, "AreaSymbols", areas_html,
          "Area symbols: fill, outline, texture. A texture keeps the map legible in greyscale print.")
    points_html, n_points = symbol_card(T, symbols, "point", args.group)
    write(args.out, "PointSymbols", points_html,
          "Point symbols in mm. Content (number, letter) is set by a typography role, not by the symbol.")
    families = sorted({family_list(t["$value"])[0] for t in typography.values()})
    write(args.out, "TypeRoles", type_card(T, typography, listing["type"]["families"]),
          "One typography role per object class, at print size. Free approximations of the source; families: " + ", ".join(families) + ".")
    write(args.out, "Legend", legend_card(T, symbols, args.group),
          "The legend is the checklist: whatever it lists the map must draw, and the other way round.")
    count = 7
    if args.board:
        write(args.out, "SourceReference", board_card(args.board),
              "The prepared source with every measurement located. Reference, not asset: never trace it into the design.")
        count += 1

    if args.single_page:
        page = single_page(args.out, listing, ext(data).get("name", "Design system"))
        with open(args.single_page, "w") as f:
            f.write(page)
        print(f"→ {args.single_page} ({len(page) / 1048576:.1f} MiB; a plain artifact allows 16 MiB)")
    for error in dict.fromkeys(T.errors):
        print("  ✗", error)
    print(f"→ {args.out}: tokens.json + {count} specimens ({n_lines} lines, {n_areas} areas, {n_points} points, {len(typography)} type roles)")


if __name__ == "__main__":
    main()
