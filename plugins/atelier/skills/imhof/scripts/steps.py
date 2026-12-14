#!/usr/bin/env python3
"""Propose named steps from the source's own values: a few strokes, symbol sizes, type sizes, tints.

Needs: Python 3, numpy.

    python3 steps.py tokens.json --out 07-build [--source] [--ink source.palette.violet --paper source.palette.paper]
        [--tolerance 0.15] [--grid iso-pens,pt-scale]

Measured values are honest but scattered: every symbol carries its own number (1.0, 1.8, 0.6, 0.38,
0.35, 0.3, 0.15 mm …) and nobody sees that these are four or five strokes. This script groups the
values of each family into a few named steps — derived from the source, not imposed on it — and
shows which value falls into which step and how far it is from it. It never changes tokens.json;
the tailoring round decides, and the design system then refers to the steps by alias
(`"width": "{size.stroke.thin}"`).

Families
  stroke   line widths, outline and tick widths, hatch line widths, mm tokens that are widths
           → hairline · thin · regular · strong · heavy …   (widthMeaning "stroke")
  clearance the width per side of casings, a street's edge → hairline · thin · regular …
           (widthMeaning "clearance-per-side"; kept apart from stroke even where a value is the same)
  symbol   marker sizes and diameter/edge/size tokens (mm) → xs · s · m · l · xl …
  dash     dash and gap lengths (mm) → short · medium · long …
  type     print sizes of the typography roles (pt) → xs · s · m · l · xl …
  tint     palette tones on the paper → ink line of one ink → <ink>-20, <ink>-50 … (10 % steps, only
           where the tone really is a tint; others stay as they are)

Which family an mm number token joins: its group decides first (size.stroke.*, size.line.* → stroke;
size.symbol.* → symbol; size.dash.* → dash; size.clearance.* → clearance; the same under source.), then its own name (diameter, edge,
size → symbol; dash → dash; width, stroke, line, band, casing, outline, tick, hairline → stroke). Lengths,
distances and formats (sheet, page, format, paper, spacing groups, a scale-bar length) are no widths:
they join no family and are listed under "not a step family".

Values within --tolerance (relative, default 0.2 for mm and 0.08 for pt) above the median of the
current step join it; the step value is the members' median. A plain line directly under a narrower
line of another colour is recognised as a casing (the street's edge): its width per side goes into
the clearance family (size.clearance.*, widthMeaning "clearance-per-side"), and steps.md suggests the
layer kind `casing` with `{size.clearance.<step>}`. Every proposed step in steps.json carries its
widthMeaning (`stroke` for the stroke family, `clearance-per-side` for clearance). --grid snaps the step values to an
outside grid as well (iso-pens: ISO 128 pen widths; pt-scale: 5 6 7 8 9 10 11 12 14 16 18 20 24 …),
only if the user asked for that in the tailoring round.

Output: steps.md (tables per family) and steps.json (the proposed step tokens as a DTCG fragment plus
which value would become which alias). A stroke width of 0 is a hairline: listed on its own line, kept
out of every system. A value that is not 0 but rounds to 0 at its family's precision (0.004 mm at 0.05)
is kept out of the systems as well and listed as "rounds to 0: a hairline, or measure again". Tints are
listed by coverage, strongest first; when the names contradict the measured lightness (violet-30
darker than violet-50) steps.md says so in a warning line.

--source reads the group "source" (stage 3, before tailoring) instead of the design system. Without it
(stage 5: raw numbers left in the design system?) the files are steps-design.md and steps-design.json,
and the size.* step tokens themselves are not counted; steps.md and steps.json stay as stage 3 left them.

For a Ruby reader: `group_into_steps` is `values.sort.slice_when { |a, b| b > first * (1 + tol) }`.
"""
import argparse
import json
import math
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import hex_to_rgb, rgb_to_hex, srgb_to_oklab, oklab_to_hex, delta_e_ok, _lin, _gamma  # noqa: E402
from build_tokens import Tokens, ext, groups_with  # noqa: E402

ISO_PENS = [0.1, 0.13, 0.18, 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0]
PT_SCALE = [5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48]
NAMES = {
    "stroke": {1: ["regular"], 2: ["thin", "strong"], 3: ["thin", "regular", "strong"],
               4: ["hairline", "thin", "regular", "strong"], 5: ["hairline", "thin", "regular", "strong", "heavy"],
               6: ["hairline", "thin", "regular", "medium", "strong", "heavy"]},
    "symbol": {1: ["m"], 2: ["s", "l"], 3: ["s", "m", "l"], 4: ["xs", "s", "m", "l"], 5: ["xs", "s", "m", "l", "xl"],
               6: ["xs", "s", "m", "l", "xl", "xxl"]},
    "dash": {1: ["regular"], 2: ["short", "long"], 3: ["short", "medium", "long"]},
}
NAMES["type"] = NAMES["symbol"]
NAMES["clearance"] = NAMES["stroke"]
SIZE_WORDS = ("diameter", "edge", "size")
WIDTH_WORDS = ("width", "stroke", "line", "band", "casing", "outline", "tick", "hairline")
FAMILY_GROUPS = {"stroke": "stroke", "line": "stroke", "clearance": "clearance", "symbol": "symbol", "dash": "dash"}
WIDTH_MEANING = {"stroke": "stroke", "clearance": "clearance-per-side"}
FORMAT_GROUPS = ("sheet", "page", "format", "paper", "spacing")


def family_of(path: str, unit: str):
    """Which step family an mm number token belongs to, or None (a length, distance or format: no step).

    The group decides first (size.stroke.*, source.size.line.* → stroke; size.symbol.* → symbol;
    size.dash.* → dash), then the token's own name (diameter/size → symbol, *width/band → stroke).
    Sheet formats, scale-bar lengths and spacings are not widths and must not become stroke steps.
    """
    if unit != "mm":
        return None
    parts = path.split(".")
    if parts[0] == "source":
        parts = parts[1:]
    if len(parts) >= 3 and parts[0] == "size" and parts[1] in FAMILY_GROUPS:
        return FAMILY_GROUPS[parts[1]]
    if any(part in FORMAT_GROUPS for part in parts[:-1]):
        return None
    last = parts[-1]
    if last in SIZE_WORDS:
        return "symbol"
    if last == "dash":
        return "dash"
    if any(word in last for word in WIDTH_WORDS):
        return "stroke"
    return None


# ---------------------------------------------------------------- collecting values

def collect(T: Tokens, data: dict, source: bool) -> dict:
    """{family: [(where, value)]} for every raw number (aliases are already steps and are skipped)."""
    found = {"stroke": [], "clearance": [], "symbol": [], "dash": [], "type": [], "casings": [], "other": []}
    numbers = T.of_type("source.", "number") if source else T.design("number")
    for path, token in numbers.items():
        if not source and path.startswith("size."):
            continue   # the steps themselves: counting them would propose steps for the steps
        value = token["$value"]
        if not isinstance(value, (int, float)):
            continue
        unit = ext(token).get("unit")
        family = family_of(path, unit)
        if family:
            found[family].append((path, value))
        elif unit == "mm":
            found["other"].append((path, value))
    if source:
        symbol_groups = groups_with(data.get("source", {}), "symbol", ("source",), include_source=True)
    else:
        symbol_groups = groups_with(data, "symbol")
    for path, group in symbol_groups:
        name = ".".join(path)
        layers = ext(group)["symbol"].get("layers", [])
        for index, layer in enumerate(layers):
            where = f"{name} layer {index}"
            casing = looks_like_casing(layers, index)
            if casing is not None:
                found["casings"].append((where, layer["width"], layers[index + 1]["width"], casing))
                found["clearance"].append((f"{where} casing per side", casing))
                continue
            for key in ("width", "outlineWidth"):
                if isinstance(layer.get(key), (int, float)):
                    found["stroke"].append((f"{where} {key}", layer[key]))
            if isinstance(layer.get("size"), (int, float)):
                found["symbol"].append((f"{where} size", layer["size"]))
            for number, dash in enumerate(layer.get("dash", [])):
                if isinstance(dash, (int, float)):
                    found["dash"].append((f"{where} dash[{number}]", dash))
            tick = layer.get("tick", {})
            if isinstance(tick.get("width"), (int, float)):
                found["stroke"].append((f"{where} tick width", tick["width"]))
    type_roles = T.of_type("source.", "typography") if source else T.design("typography")
    for path, token in type_roles.items():
        match = re.match(r"^\s*([\d.]+)\s*pt\s*$", str(ext(token).get("printSize", "")))
        if match:
            found["type"].append((path, float(match.group(1))))
    return found


def looks_like_casing(layers: list, index: int):
    """If layer `index` is a plain line directly under a narrower line of another colour, it is the
    street's edge: return the width per side (bottom − top) / 2, else None."""
    layer = layers[index]
    if layer.get("kind", "line") != "line" or index + 1 >= len(layers):
        return None
    above = layers[index + 1]
    if above.get("kind", "line") != "line" or above.get("dash") or layer.get("dash"):
        return None
    bottom, top = layer.get("width"), above.get("width")
    if not isinstance(bottom, (int, float)) or not isinstance(top, (int, float)) or bottom <= top:
        return None
    per_side = round((bottom - top) / 2, 3)
    if per_side > 0.3 or layer.get("color") == above.get("color"):
        return None
    return per_side


# ---------------------------------------------------------------- grouping

def group_into_steps(values: list, tolerance: float) -> list:
    """Sorted (where, value) pairs → list of steps, each a list of members.

    A value joins the current step while it is within `tolerance` above the step's median so far."""
    steps = []
    for where, value in sorted(values, key=lambda pair: pair[1]):
        if steps:
            median = statistics.median(v for _w, v in steps[-1])
            if value <= median * (1 + tolerance):
                steps[-1].append((where, value))
                continue
        steps.append([(where, value)])
    return steps


def nearest(value: float, grid: list) -> float:
    best = grid[0]
    for step in grid:
        if abs(step - value) < abs(best - value):
            best = step
    return best


def step_names(family: str, count: int) -> list:
    table = NAMES.get(family, {})
    if count in table:
        return table[count]
    return [f"{family}-{n}" for n in range(1, count + 1)]


def round_to(value: float, precision: float) -> float:
    return round(round(value / precision) * precision, 3)


# What "a nice number" means per family, and which modules and ratios are tried.
RULES = {
    "stroke": {"precision": 0.05, "modules": [0.1, 0.125, 0.15, 0.2, 0.25], "ratios": [1.5, 2 ** 0.5, 2.0]},
    "symbol": {"precision": 0.5, "modules": [0.25, 0.5, 1.0], "ratios": [1.25, 1.5, 2 ** 0.5]},
    "dash": {"precision": 0.5, "modules": [0.5, 1.0], "ratios": [1.5, 2.0]},
    "type": {"precision": 0.5, "modules": [1.0, 2.0], "ratios": [1.2, 1.25, 4 / 3, 1.5, 1.618]},
}
RULES["clearance"] = RULES["stroke"]


def score(raw: list, values: list) -> dict:
    """How well a system fits the measured steps: deviations, and steps it merges."""
    deviations = []
    for r, v in zip(raw, values):
        deviations.append(abs(v - r) / r if r else 0.0)
    merges = len(values) - len(set(values))
    return {"values": values, "max": max(deviations), "mean": sum(deviations) / len(deviations), "merges": merges}


def rounded_system(raw: list, rule: dict) -> dict:
    values = [round_to(r, rule["precision"]) for r in raw]
    if family_floor(values):
        values = [max(v, rule["precision"]) for v in values]
    result = score(raw, values)
    result["name"] = f"rounded to {rule['precision']}"
    return result


def family_floor(values: list) -> bool:
    return any(v == 0 for v in values)


def module_system(raw: list, rule: dict, limit: float) -> dict:
    """Every step a whole multiple of one module (e.g. 0.5 mm: 3× · 5× · 8× · 10×).

    The largest module wins that changes no step by more than `limit` and merges none — small
    factors are what makes a system coherent; 0.05 mm fits anything and says nothing. If none
    qualifies, the largest module within twice the limit is shown as the coherent alternative."""
    candidates = []
    for module in sorted(rule["modules"], reverse=True):
        values = []
        for r in raw:
            values.append(round(max(1, round(r / module)) * module, 3))
        result = score(raw, values)
        result["name"] = f"multiples of {module}"
        result["factors"] = [round(v / module) for v in values]
        candidates.append(result)
    for result in candidates:
        if result["max"] <= limit and result["merges"] == 0:
            return result
    for result in candidates:
        if result["max"] <= 2 * limit:
            return result
    return candidates[-1]


def ratio_system(raw: list, rule: dict) -> dict:
    """Every step anchor × ratio^k (a modular scale), anchored on one of the measured steps,
    rounded to the family's precision."""
    best = None
    for ratio in rule["ratios"]:
        for anchor in raw:
            values = []
            for r in raw:
                k = round(math.log(r / anchor, ratio))
                values.append(max(round_to(anchor * ratio ** k, rule["precision"]), rule["precision"]))
            result = score(raw, values)
            result["name"] = f"ratio {ratio:.3g} from {anchor}"
            if best is None or (result["merges"], result["max"], result["mean"]) < (best["merges"], best["max"], best["mean"]):
                best = result
    return best


def choose(family: str, systems: dict, limit: float) -> dict:
    """The first coherent system that changes no step by more than `limit` and merges none —
    for type a modular scale first, for sizes a module first — else the rounded values.
    The tailoring round can pick another."""
    order = ["ratio", "module"] if family == "type" else ["module", "ratio"]
    for kind in order:
        system = systems[kind]
        if system["max"] <= limit and system["merges"] == 0:
            return system
    return systems["rounded"]


def propose(family: str, values: list, tolerance: float, grid: list, unit: str, limit: float) -> dict:
    """Steps for one family: measured steps, three candidate systems, the chosen one.

    A value of 0 is a hairline (the thinnest line the renderer draws), not a width: it stays out of
    every system and is only listed under "hairlines". A value that is not 0 but rounds to 0 at the
    family's precision is no step either: it is listed under "rounds_to_zero" ((where, value) pairs)."""
    rule = RULES[family]
    hairlines = [where for where, value in values if value == 0]
    tiny = [(where, value) for where, value in values if value != 0 and round_to(value, rule["precision"]) == 0]
    values = [(where, value) for where, value in values if value != 0 and round_to(value, rule["precision"]) != 0]
    if not values:
        return {"steps": [], "systems": [], "chosen": "none", "hairlines": hairlines, "rounds_to_zero": tiny}
    groups = group_into_steps(values, tolerance)
    names = step_names(family, len(groups))
    raw = []
    for members in groups:
        raw.append(round(statistics.median(v for _w, v in members), 3))
    by_kind = {"rounded": rounded_system(raw, rule), "module": module_system(raw, rule, limit), "ratio": ratio_system(raw, rule)}
    systems = [by_kind["rounded"], by_kind["module"], by_kind["ratio"]]
    chosen = choose(family, by_kind, limit)
    final = list(chosen["values"])
    if grid:
        final = [nearest(v, grid) for v in final]
    steps = []
    for name, members, measured, value in zip(names, groups, raw, final):
        spread = 0.0
        for _where, member in members:
            spread = max(spread, abs(member - value) / value if value else 0.0)
        steps.append({"name": name, "value": value, "measured": measured, "unit": unit, "members": members, "spread": spread})
    return {"steps": steps, "systems": systems, "chosen": chosen["name"] + (" + outside grid" if grid else ""),
            "hairlines": hairlines, "rounds_to_zero": tiny}


# ---------------------------------------------------------------- tints

def mix(paper_hex: str, ink_hex: str, t: float, space: str) -> str:
    """Tint t (0 = paper, 1 = ink), mixed in OKLab ("oklab") or in linear light ("light", an ideal screen)."""
    if space == "light":
        paper = [_lin(c) for c in hex_to_rgb(paper_hex)]
        ink = [_lin(c) for c in hex_to_rgb(ink_hex)]
        return rgb_to_hex([_gamma(p + (i - p) * t) for p, i in zip(paper, ink)])
    paper = srgb_to_oklab(hex_to_rgb(paper_hex))
    ink = srgb_to_oklab(hex_to_rgb(ink_hex))
    return oklab_to_hex([p + (i - p) * t for p, i in zip(paper, ink)])


def tint_fit(paper_hex: str, ink_hex: str, tone_hex: str):
    """Best tint for a tone: (t, space, error); error = largest sRGB channel difference (0–1)."""
    best = (0.0, "oklab", 1.0)
    for space in ("oklab", "light"):
        for step in range(101):
            t = step / 100
            error = 0.0
            for a, b in zip(hex_to_rgb(mix(paper_hex, ink_hex, t, space)), hex_to_rgb(tone_hex)):
                error = max(error, abs(a - b))
            if error < best[2]:
                best = (t, space, error)
    return best


def luma(hex_colour: str) -> float:
    """Rec. 709 luma on gamma-coded sRGB, 0-1 (the measure imhof uses for lightness)."""
    r, g, b = hex_to_rgb(hex_colour)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def tints(T: Tokens, palette: dict, ink: str, paper: str) -> list:
    """One row per tone, tints first and by coverage (percent of the ink) from strong to light, then the rest."""
    rows = []
    ink_hex = T.resolve(ink)[1]
    paper_hex = T.resolve(paper)[1]
    ink_name = ink.split(".")[-1]
    for path in palette:
        if path in (ink, paper):
            continue
        tone_hex = T.resolve(path)[1]
        t, space, error = tint_fit(paper_hex, ink_hex, tone_hex)
        if error >= 0.03:
            rows.append({"token": path, "raw": tone_hex, "proposal": "not a tint of " + ink_name, "note": f"off by {error:.3f}"})
            continue
        percent = int(round(t * 10) * 10)
        stepped = mix(paper_hex, ink_hex, percent / 100, space)
        distance = delta_e_ok(srgb_to_oklab(hex_to_rgb(tone_hex)), srgb_to_oklab(hex_to_rgb(stepped)))
        rows.append({"token": path, "raw": tone_hex, "proposal": f"{ink_name}-{percent} {stepped}", "percent": percent,
                     "note": f"fit t={t:.2f} ({space}), ΔE_OK {distance:.3f} to the 10 % step"})
    return sorted(rows, key=lambda row: -row.get("percent", -1))


def tint_name_warnings(rows: list) -> list:
    """Warning lines where a tint with less ink is darker than one with more ink (violet-30 darker than violet-50).

    The names come from the fitted coverage, which is mixed in OKLab or in linear light per tone; two tones
    fitted in different spaces can then be named against their measured lightness."""
    tones = [(row["percent"], row["proposal"].split()[0], luma(row["raw"])) for row in rows if "percent" in row]
    lines = []
    for less, name_less, luma_less in tones:
        for more, name_more, luma_more in tones:
            if less < more and luma_less < luma_more:
                lines.append(f"**warning:** {name_less} (luma {luma_less:.2f}) is darker than {name_more} "
                             f"(luma {luma_more:.2f}) - the names contradict the measured lightness; check them")
    return lines


def listing_lines(family: str, result: dict) -> list:
    """The lines about values kept out of a family's steps: zeros, and values that round to 0."""
    lines = []
    unit = "pt" if family == "type" else "mm"
    if result["hairlines"]:
        if family == "stroke":
            lines.append("- hairline (0) — kept as QGIS hairline: " + ", ".join(result["hairlines"]))
        else:
            lines.append("- zero values, kept out of the steps: " + ", ".join(result["hairlines"]))
    if result["rounds_to_zero"]:
        advice = "a hairline, or measure again" if family == "stroke" else "measure again"
        lines.append(f"- rounds to 0: {advice} - " + ", ".join(f"{where} {value} {unit}" for where, value in result["rounds_to_zero"]))
    return lines + [""] if lines else lines


# ---------------------------------------------------------------- output

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tokens")
    parser.add_argument("--out", required=True)
    parser.add_argument("--source", action="store_true", help='read the "source" group instead of the design system')
    parser.add_argument("--ink", help="palette path of the solid ink, for tint steps")
    parser.add_argument("--paper", help="palette path of the paper, for tint steps")
    parser.add_argument("--tolerance", type=float, help="relative tolerance per step (default 0.2 mm, 0.08 pt)")
    parser.add_argument("--max-deviation", type=float, default=0.12,
                        help="largest change of a measured step a coherent system may make (default 0.12)")
    parser.add_argument("--grid", default="", help="comma list: iso-pens, pt-scale — only if the user wants an outside grid")
    args = parser.parse_args()

    with open(args.tokens, encoding="utf-8") as f:
        data = json.load(f)
    T = Tokens(data)
    for flag in ("ink", "paper"):
        path = getattr(args, flag)
        if path:
            before = len(T.errors)
            T.resolve(path)
            if len(T.errors) > before:
                print(f"error: --{flag} {path}: " + "; ".join(T.errors[before:]), file=sys.stderr)
                sys.exit(2)
    if bool(args.ink) != bool(args.paper):
        print("note: tint steps are skipped — they need --ink and --paper together", file=sys.stderr)
    grids = args.grid.split(",") if args.grid else []
    found = collect(T, data, args.source)

    families = {}
    for family, unit, default_tolerance, grid in (("stroke", "mm", 0.2, ISO_PENS if "iso-pens" in grids else None),
                                                   ("clearance", "mm", 0.2, None),
                                                   ("symbol", "mm", 0.2, None),
                                                   ("dash", "mm", 0.2, None),
                                                   ("type", "pt", 0.08, PT_SCALE if "pt-scale" in grids else None)):
        if found[family]:
            families[family] = propose(family, found[family], args.tolerance or default_tolerance, grid, unit,
                                       args.max_deviation)

    lines = ["# Steps proposal", "",
             "_derived from the values the file holds — a proposal for the tailoring round; tokens.json is unchanged_", ""]
    fragment = {"size": {}}
    replace = {}
    for family, result in families.items():
        token_group = family
        steps = result["steps"]
        unit = "pt" if family == "type" else "mm"
        lines += [f"## {family}", ""]
        lines += listing_lines(family, result)
        if not steps:
            continue
        lines += [f"**Chosen: {result['chosen']}**", "",
                  "| system | values | largest change | mean change | merges |", "|---|---|---|---|---|"]
        for system in result["systems"]:
            values = " · ".join(str(v) for v in system["values"])
            if system.get("factors"):
                values += "  (" + " · ".join(f"{f}×" for f in system["factors"]) + ")"
            lines.append(f"| {system['name']} | {values} {unit} | {system['max'] * 100:.0f} % | {system['mean'] * 100:.0f} % | {system['merges']} |")
        lines += ["", "| step | value | measured | members (raw) | largest deviation |", "|---|---|---|---|---|"]
        fragment["size"][token_group] = {}
        for step in steps:
            members = ", ".join(f"{where} {raw}" for where, raw in step["members"])
            lines.append(f"| {step['name']} | {step['value']} {unit} | {step['measured']} | {members} | {step['spread'] * 100:.0f} % |")
            evidence = f"{result['chosen']}; measured median {step['measured']} of " + ", ".join(f"{where} {raw}" for where, raw in step["members"])
            meaning = {"widthMeaning": WIDTH_MEANING[family]} if family in WIDTH_MEANING else {}
            fragment["size"][token_group][step["name"]] = {
                "$type": "number", "$value": step["value"],
                "$extensions": {"de.sternprodukt": {"unit": step["unit"], **meaning, "status": "derived", "evidence": evidence[:400]}}}
            for where, _raw in step["members"]:
                replace[where] = "{size." + token_group + "." + step["name"] + "}"
        lines.append("")

    if found["other"]:
        lines += ["## not a step family", "", "Lengths, distances and formats in mm (sheet size, scale-bar length, spacings). They are no",
                  "widths and get no steps; consider moving them out of `size` (e.g. sheet and scale into their own group).", "",
                  "| token | value |", "|---|---|"]
        lines += [f"| {where} | {value} mm |" for where, value in found["other"]]
        lines.append("")
    if found["casings"]:
        lines += ["## casings", "", "These bottom layers are the edge of the line above them. Model them as",
                  '`{"kind": "casing", "width": "{size.clearance.<step>}"}` (width per side; the clearance family, widthMeaning',
                  '`clearance-per-side`) - they then follow the line instead of being a separate total to keep in sync.', "",
                  "| layer | total | line above | per side |", "|---|---|---|---|"]
        for where, total, top, per_side in found["casings"]:
            lines.append(f"| {where} | {total} mm | {top} mm | {per_side} mm |")
        lines.append("")

    tint_rows = []
    if args.ink and args.paper:
        base = "source.palette." if args.source else "palette."
        tint_rows = tints(T, T.of_type(base, "color"), args.ink, args.paper)
        lines += ["## tint", "", "| tone | measured | proposal | note |", "|---|---|---|---|"]
        for row in tint_rows:
            lines.append(f"| {row['token']} | {row['raw']} | {row['proposal']} | {row['note']} |")
        lines.append("")
        warnings = tint_name_warnings(tint_rows)
        if warnings:
            lines += warnings + [""]

    # The source run (stage 3) owns steps.md/steps.json; the design-system run (stage 5) must not overwrite them.
    stem = "steps" if args.source else "steps-design"
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, stem + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    with open(os.path.join(args.out, stem + ".json"), "w", encoding="utf-8") as f:
        systems = {}
        for family, result in families.items():
            systems[family] = {"chosen": result["chosen"], "candidates": result["systems"]}
        hairlines = {family: result["hairlines"] for family, result in families.items() if result["hairlines"]}
        tiny = {family: [list(pair) for pair in result["rounds_to_zero"]] for family, result in families.items() if result["rounds_to_zero"]}
        json.dump({"tokens": fragment, "replace": replace, "systems": systems, "hairlines": hairlines, "roundsToZero": tiny,
                   "tints": tint_rows}, f, indent=2, ensure_ascii=False)
    counts = ", ".join(f"{family} {len(result['steps'])}" for family, result in families.items())
    print(f"→ {args.out}/{stem}.md, {stem}.json — steps: {counts}" + (f", tints {len(tint_rows)}" if tint_rows else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
