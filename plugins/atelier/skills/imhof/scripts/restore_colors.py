#!/usr/bin/env python3
"""Restore faded print colours: one fade factor per process ink (C, M, Y, K), estimated from references in the image.

Needs: Python 3, numpy, Pillow (and build_tokens.py next to it for reading tokens.json).

    python3 restore_colors.py --references references.csv --tokens tokens.json --out 08-restore \\
        [--image measure.png] [--into tokens.json]

A printed map fades ink by ink: yellow and magenta go first, black and cyan last. The model: every ink's
coverage is multiplied by a factor f (0…1), and the print sits on the paper tone you see now:

    seen = rgb(f · cmyk(printed)) × paper

The CMYK conversion is naive (K = 1 − max(R,G,B), no ICC profile); the evidence says so. The goal is the
original state of the print, not the official colour: a flag red printed as M100 Y100 was never #ef4135.
That is why a reference may carry `target_cmyk` (the coverage as it was printed), which wins over `target_hex`.

references.csv, one row per reference, UTF-8:

    name,target_cmyk,target_hex,target_source,measured_hex,x,y,r
    paper,,,,#f2e8cf,,,
    Flaggenrot,0 1 1 0,,flag spec,,812,430,12

  name            any text; "paper" is the white point row (empty target_hex there means #ffffff, recorded as an assumption)
  target_cmyk     four numbers 0…1 separated by spaces: C M Y K as printed
  target_hex      the target as a colour, when no coverage is known
  target_source   where the target comes from (goes into the report)
  measured_hex    the colour seen in the image, or x,y,r: the median over a disk of radius r pixels in --image

Outputs in --out: restored.json (the DTCG group "restored": one tone per source.palette.*, status derived, or
assumed when only the paper row exists), restore-report.md (factors, a table per reference, outliers) and, with
--image, restored-view.png (the image with the model applied, captioned "restored, not measured").
--into tokens.json writes the group "restored" into that file, replacing an existing one; nothing else changes.
source.palette.* is never touched.

The residual per reference is ΔE_OK between the restored measured value and its target. Above 0.05 the
reference is an outlier and is named with its residual (a wrongly assigned reference is not averaged away
silently); outliers are listed largest first, as the largest is the most likely wrongly assigned one. A factor
estimate outside 0…1 (beyond a 0.02 tolerance) is clamped and recorded under "bounded" with its raw value.

A target_cmyk goes through the same naive round trip as the measured colours (CMYK → RGB → CMYK) before the fit,
so both sides are in the same space. That changes nothing when C, M or Y is 0; with all three above 0 the round
trip moves their common (grey) share into K (K = 1 − max), so the fit sees the K the naive conversion gives, not the
K as printed. The strong-reference counts below are taken after this round trip too.

The tailoring recommends "restored" when the median residual is ≤ 0.03, the maximum ≤ 0.06, and every fitted ink
has a spare reference: at least two references whose target coverage of that ink is strong (≥ 0.5). An ink seen in
one reference only is fitted exactly to it, so its residual is 0 by construction and proves nothing (one K100 text
sample: K fitted, residual 0). A weak coverage (above 0.1, so it enters the fit) barely weighs in the least squares
(0.15² against 1²) and does not count as a check; this also keeps out the K a hex target picks up in the naive
conversion. The evidence records "limits" (the three numbers above, so build_tokens.py prints them from the file
instead of keeping a copy), "references_per_ink" (per fitted ink, the references with a strong coverage),
"spare_references" (the smallest count minus one, 0 when nothing was fitted) and "recommend_reason" (why not, or
null).

For a Ruby reader: `x[..., 0]` is the first channel of an array of any shape (like `map(&:first)` over the last
axis); `np.where(mask, a, b)` picks per element; `np.clip(x, 0, 1)` is `x.clamp(0, 1)` for a whole array.
"""
import argparse
import csv
import json
import os
import statistics
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import (hex_to_rgb, rgb_to_hex, normalise_hex, srgb_to_oklab, oklab_to_oklch,  # noqa: E402
                        delta_e_ok)
from build_tokens import Tokens  # noqa: E402

INKS = ("c", "m", "y", "k")
USED = 0.1                  # an ink counts as constrained by a reference where its printed coverage exceeds this
STRONG = 0.5                # a reference checks an ink's factor (counts towards its spares) from this coverage on
CLIP_TOLERANCE = 0.02       # coverage up to this far beyond 1 is rounding noise (8-bit photo), not a clip
BOUND_TOLERANCE = 0.02      # a factor estimate this far outside 0…1 is noise, not a bound that was hit
OUTLIER = 0.05              # ΔE_OK above which a reference is named an outlier
MEDIAN_OK, MAX_OK = 0.03, 0.06
LIMITS = {"median": MEDIAN_OK, "max": MAX_OK, "outlier": OUTLIER}   # written into every tone's evidence
METHOD = "ink fade model per process ink (naive CMYK, no ICC profile), least squares from in-image references"
METHOD_PAPER_ONLY = "white point only (naive CMYK, no ICC profile): no ink references, the paper tone is divided out"
CAPTION = "restored, not measured"
CHUNK_PIXELS = 65_536       # restored_view works in strips of this many pixels (whole rows): the model's arrays are float64, 150 bytes a pixel or so


# ---------------------------------------------------------------- naive CMYK

def rgb_to_cmyk(rgb) -> np.ndarray:
    """sRGB 0…1, shape (..., 3) → CMYK 0…1, shape (..., 4). K = 1 − max(R,G,B); pure black has C = M = Y = 0."""
    rgb = np.clip(np.asarray(rgb, dtype=np.float64), 0, 1)
    k = 1 - rgb.max(axis=-1)
    rest = (1 - k)[..., None]
    cmy = np.where(rest > 1e-9, (1 - rgb - k[..., None]) / np.where(rest > 1e-9, rest, 1), 0.0)
    return np.concatenate([cmy, k[..., None]], axis=-1)


def cmyk_to_rgb(cmyk) -> np.ndarray:
    """CMYK 0…1, shape (..., 4) → sRGB 0…1, shape (..., 3): R = (1 − C)(1 − K)."""
    cmyk = np.clip(np.asarray(cmyk, dtype=np.float64), 0, 1)
    return (1 - cmyk[..., :3]) * (1 - cmyk[..., 3:4])


# ---------------------------------------------------------------- the model

def _factor_vector(factors: dict) -> np.ndarray:
    return np.array([factors[ink] for ink in INKS], dtype=np.float64)


def fade(rgb, factors: dict, paper_hex: str) -> np.ndarray:
    """Forward model: every ink coverage times its factor, printed on the paper tone. sRGB 0…1 in, sRGB 0…1 out."""
    faded = rgb_to_cmyk(rgb) * _factor_vector(factors)
    return cmyk_to_rgb(faded) * hex_to_rgb(paper_hex)


def naive(cmyk) -> np.ndarray:
    """A printed coverage as the naive conversion sees it: CMYK → RGB → CMYK. The identity whenever C, M or Y is 0;
    with all three above 0 their common (grey) share moves into K."""
    return rgb_to_cmyk(cmyk_to_rgb(np.asarray(cmyk, dtype=np.float64)))


def _unpapered(rgb, paper_rgb) -> np.ndarray:
    return np.clip(np.asarray(rgb, dtype=np.float64) / np.maximum(paper_rgb, 1e-6), 0, 1)


def fit(measured: list, target: list, paper_measured: str, paper_target: str = "#ffffff") -> dict:
    """Least squares per ink: f = Σ(m·t) / Σ(t²) over the references where that ink has t > 0.1.

    measured: hex colours seen in the image. target: per reference a hex (converted naively to CMYK) or a CMYK
    tuple (the coverage as printed, put through `naive` so both sides are in the same space). Both are divided by
    their paper first. An ink without a reference gets
    f = 1 and is listed under "unconstrained". An estimate outside 0…1 is clamped; if it is beyond the tolerance
    the ink is listed under "bounded" with its raw estimate, as {"ink", "estimate"}.
    """
    paper_m, paper_t = hex_to_rgb(paper_measured), hex_to_rgb(paper_target)
    m = np.array([rgb_to_cmyk(_unpapered(hex_to_rgb(h), paper_m)) for h in measured]).reshape(-1, 4)
    t = np.array([naive(x) if not isinstance(x, str)
                  else rgb_to_cmyk(_unpapered(hex_to_rgb(x), paper_t)) for x in target]).reshape(-1, 4)
    factors, unconstrained, bounded, per_ink = {}, [], [], {}
    for i, ink in enumerate(INKS):
        used = t[:, i] > USED
        if used.any():
            per_ink[ink] = int((t[:, i] >= STRONG).sum())
            raw = float((m[used, i] * t[used, i]).sum() / (t[used, i] ** 2).sum())
            factors[ink] = float(np.clip(raw, 0, 1))
            if not -BOUND_TOLERANCE <= raw <= 1 + BOUND_TOLERANCE:
                bounded.append({"ink": ink, "estimate": round(raw, 3)})
        else:
            factors[ink] = 1.0
            unconstrained.append(ink)
    return {"factors": factors, "paper": [normalise_hex(paper_measured), normalise_hex(paper_target)],
            "unconstrained": unconstrained, "bounded": bounded, "references_per_ink": per_ink}


def restore_array(rgb, model: dict):
    """The model inverted on an array (..., 3) of sRGB 0…1 → (restored rgb, clipped mask of shape (...))."""
    paper_m, paper_t = (hex_to_rgb(h) for h in model["paper"])
    cmyk = rgb_to_cmyk(_unpapered(rgb, paper_m)) / np.maximum(_factor_vector(model["factors"]), 1e-6)
    clipped = (cmyk > 1 + CLIP_TOLERANCE).any(axis=-1)
    return cmyk_to_rgb(np.clip(cmyk, 0, 1)) * paper_t, clipped


def restore(hex: str, model: dict) -> tuple:
    """One colour restored: (hex, whether a coverage was clipped at 1). Never an invalid hex."""
    rgb, clipped = restore_array(hex_to_rgb(hex), model)
    return rgb_to_hex(rgb), bool(clipped)


def why_not_restored(residuals: list, per_ink: dict):
    """None if "restored" can be recommended, else the reason in one sentence.

    Recommended when the median residual is ≤ 0.03, the maximum ≤ 0.06 and every fitted ink in `per_ink` (from fit:
    the references with a strong coverage of it) has at least two."""
    if not residuals:
        return "no ink references: white point only"
    if not per_ink:
        return f"no reference has an ink coverage above {USED}: no ink was fitted"
    single = [ink.upper() for ink, n in per_ink.items() if n < 2]
    if single:
        return (f"fewer than two strong references (coverage ≥ {STRONG}) for {', '.join(single)}: a factor with one "
                "is fitted exactly to it, so the residual proves nothing; add a second reference with that ink")
    median, largest = statistics.median(residuals), max(residuals)
    if median > MEDIAN_OK or largest > MAX_OK:
        return f"residual median {median:.3f}, max {largest:.3f} (limits {MEDIAN_OK}, {MAX_OK})"
    return None


def recommend_restored(residuals: list, per_ink: dict) -> bool:
    """The tailoring recommends "restored" when why_not_restored finds nothing against it."""
    return why_not_restored(residuals, per_ink) is None


def spare_references(per_ink: dict) -> int:
    """References beyond the first for the worst-covered fitted ink; 0 when nothing was fitted."""
    return max(0, min(per_ink.values()) - 1) if per_ink else 0


def _lab(hex_: str) -> np.ndarray:
    return srgb_to_oklab(hex_to_rgb(hex_))


# ---------------------------------------------------------------- reading references

def parse_cmyk(text: str, name: str) -> tuple:
    try:
        values = tuple(float(v) for v in text.replace(",", " ").split())
    except ValueError:
        values = ()
    if len(values) != 4 or not all(0 <= v <= 1 for v in values):
        raise SystemExit(f"reference {name!r}: target_cmyk needs four numbers 0…1 (C M Y K), got {text!r}")
    return values


def disk_median(img: np.ndarray, x: float, y: float, r: float) -> str:
    h, w = img.shape[:2]
    yy, xx = np.ogrid[0:h, 0:w]      # a column and a row of numbers, broadcast against each other
    inside = (xx - x) ** 2 + (yy - y) ** 2 <= r * r
    if not inside.any():
        raise SystemExit(f"measuring disk x={x} y={y} r={r} lies outside the {w}×{h} image")
    return rgb_to_hex(np.median(img[inside].astype(np.float64), axis=0) / 255)


def read_references(path: str, image: np.ndarray = None) -> list:
    """Rows of references.csv as dicts: name, measured (hex), target (hex or CMYK tuple or None), source, target_hex."""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            row = {k: (v or "").strip() for k, v in raw.items() if k}
            name = row.get("name", "")
            if not name:
                raise SystemExit("references.csv: a row without a name")
            if row.get("measured_hex"):
                measured = normalise_hex(row["measured_hex"])
            elif row.get("x") and row.get("y") and row.get("r"):
                if image is None:
                    raise SystemExit(f"reference {name!r}: x,y,r need --image to measure in")
                measured = disk_median(image, float(row["x"]), float(row["y"]), float(row["r"]))
            else:
                raise SystemExit(f"reference {name!r}: set measured_hex, or x,y,r with --image")
            entry = {"name": name, "measured": measured, "source": row.get("target_source", ""),
                     "cmyk": None, "target_hex": None}
            if row.get("target_cmyk"):
                entry["cmyk"] = parse_cmyk(row["target_cmyk"], name)
            if row.get("target_hex"):
                entry["target_hex"] = normalise_hex(row["target_hex"])
            rows.append(entry)
    return rows


def split_paper(rows: list) -> tuple:
    """(paper_measured, paper_target, target_assumed, the ink references)."""
    papers = [r for r in rows if r["name"].lower() == "paper"]
    if len(papers) != 1:
        raise SystemExit('references.csv needs exactly one row named "paper" (the white point)')
    paper = papers[0]
    target = paper["target_hex"]
    return paper["measured"], target or "#ffffff", target is None, [r for r in rows if r is not papers[0]]


def target_of(ref: dict, name: str):
    """What a reference is fitted against: the CMYK tuple if set (it wins), else the hex."""
    if ref["cmyk"] is not None:
        return ref["cmyk"]
    if ref["target_hex"]:
        return ref["target_hex"]
    raise SystemExit(f"reference {name!r}: set target_cmyk or target_hex")


def target_hex_of(target, paper_target: str) -> str:
    """The target as a colour on the target paper, for the residual: the naive RGB of a CMYK, or the hex itself."""
    if isinstance(target, str):
        return target
    return rgb_to_hex(cmyk_to_rgb(np.array(target)) * hex_to_rgb(paper_target))


# ---------------------------------------------------------------- output

def tone_value(hex_: str) -> dict:
    """The tone layout of source.palette.*: OKLCH components (rounded) and the hex they agree with."""
    L, C, h = oklab_to_oklch(_lab(hex_))
    return {"colorSpace": "oklch", "components": [round(float(L), 3), round(float(C), 3), round(float(h), 1)],
            "hex": hex_}


def build_group(tones: dict, model: dict, residuals: list, outliers: list, paper_info: dict, status: str,
                method: str, names: list, reason) -> dict:
    evidence = {
        "method": method,
        "references": names,
        "factors": {ink: round(f, 3) for ink, f in model["factors"].items()},
        "unconstrained": model["unconstrained"],
        "bounded": model["bounded"],
        "paper": paper_info,
        "residual_dE_ok": {"median": round(statistics.median(residuals), 4) if residuals else None,
                           "max": round(max(residuals), 4) if residuals else None},
        "outliers": outliers,
        "references_per_ink": model["references_per_ink"],
        "spare_references": spare_references(model["references_per_ink"]),
        "recommend_restored": reason is None,
        "recommend_reason": reason,
        "limits": dict(LIMITS),
    }
    palette = {}
    for path, (hex_, clipped) in tones.items():
        node = palette
        *parents, leaf = path.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = {"$type": "color", "$value": tone_value(hex_),
                      "$extensions": {"de.sternprodukt": {"status": status, "from": "{source.palette." + path + "}",
                                                          "clipped": clipped, "evidence": evidence}}}
    return {"restored": {"palette": palette}}


def report_text(model: dict, rows: list, outliers: list, paper_info: dict, tones: dict, evidence_method: str,
                residuals: list, reason) -> str:
    lines = ["# Restore report", "", f"_{evidence_method}_", "",
             "restored, not measured: the values below are estimates; `source.palette.*` is unchanged.", "",
             "## Fade factors", "", "| ink | factor | |", "|---|---|---|"]
    for ink in INKS:
        bound = next((b for b in model["bounded"] if b["ink"] == ink), None)
        note = ("no reference, left at 1" if ink in model["unconstrained"]
                else f"bounded: raw estimate {bound['estimate']:.3f}, clamped to 0…1" if bound else "")
        lines.append(f"| {ink.upper()} | {model['factors'][ink]:.3f} | {note} |")
    assumed = " (assumed: no target given)" if paper_info["target_assumed"] else ""
    lines += ["", f"Paper: measured {paper_info['measured']}, target {paper_info['target']}{assumed}", ""]
    lines += ["## References", "", "_largest residual first_", "", "| reference | measured | target | restored | ΔE_OK | |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -r["residual"]):     # largest residual first
        mark = "outlier" if r["residual"] > OUTLIER else ""
        lines.append(f"| {r['name']} | {r['measured']} | {r['target_text']} | {r['restored']} | {r['residual']:.3f} | {mark} |")
    if residuals:
        counts = ", ".join(f"{ink.upper()} {n}" for ink, n in model["references_per_ink"].items())
        lines += ["", f"Residual: median {statistics.median(residuals):.3f}, max {max(residuals):.3f}; "
                      f"strong references per fitted ink: {counts} "
                      f"(restored recommended: median ≤ {MEDIAN_OK}, max ≤ {MAX_OK}, every fitted ink in at least two "
                      f"references with coverage ≥ {STRONG}) — " + ("recommended" if reason is None else f"not recommended: {reason}")]
    lines += ["", "## Outliers", ""]
    if outliers:
        lines += ["_largest residual first: the most likely wrongly assigned reference_", ""]
        lines += [f"- {o['name']}: ΔE_OK {o['residual_dE_ok']:.3f} (above {OUTLIER}); check that its target is the right one" for o in outliers]
    else:
        lines.append(f"none (every residual ≤ {OUTLIER})")
    lines += ["", "## Tones", "", "| tone | measured | restored | clipped |", "|---|---|---|---|"]
    for path, (source_hex, hex_, clipped) in tones.items():
        lines.append(f"| {path} | {source_hex} | {hex_} | {'yes' if clipped else ''} |")
    return "\n".join(lines) + "\n"


def restored_view(img: np.ndarray, model: dict) -> Image.Image:
    """The image with the model applied per pixel, a caption band below it. Done in strips of CHUNK_PIXELS (the
    model's arrays are float64 with four inks per pixel, some 150 bytes a pixel: 1.8 GB on a 12 MP photo); each strip
    comes in as float32, the picture is written straight into the result."""
    h, w = img.shape[:2]
    # Pillow's default font is tiny: draw the caption small, then scale it to the image width
    text = Image.new("L", (160, 14), 0)
    ImageDraw.Draw(text).text((3, 1), CAPTION, fill=255)
    scale = max(1, w // 640)
    text = text.resize((text.width * scale, text.height * scale), Image.NEAREST)
    band = Image.new("RGB", (w, text.height), (0, 0, 0))
    band.paste((255, 255, 255), (0, 0), text)
    view = np.empty((h + band.height, w, 3), np.uint8)
    rows = max(1, CHUNK_PIXELS // w)
    for top in range(0, h, rows):
        strip = slice(top, min(top + rows, h))
        rgb, _clipped = restore_array(img[strip].astype(np.float32) / 255, model)
        view[strip] = np.round(np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    view[h:] = np.asarray(band)
    return Image.fromarray(view)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--references", required=True, help="references.csv")
    parser.add_argument("--tokens", required=True, help="tokens.json with source.palette.*")
    parser.add_argument("--out", required=True)
    parser.add_argument("--image", help="the image the x,y,r references are measured in; also gets restored-view.png")
    parser.add_argument("--into", help='tokens.json to write the group "restored" into (replaces an existing one)')
    args = parser.parse_args()

    image = np.array(Image.open(args.image).convert("RGB")) if args.image else None
    rows = read_references(args.references, image)
    paper_measured, paper_target, target_assumed, refs = split_paper(rows)

    targets = [target_of(r, r["name"]) for r in refs]
    model = fit([r["measured"] for r in refs], targets, paper_measured, paper_target)
    paper_info = {"measured": normalise_hex(paper_measured), "target": normalise_hex(paper_target),
                  "target_assumed": target_assumed}

    table, residuals, outliers = [], [], []
    for r, target in zip(refs, targets):
        target_hex = target_hex_of(target, paper_target)
        restored_hex, _ = restore(r["measured"], model)
        residual = delta_e_ok(_lab(restored_hex), _lab(target_hex))
        residuals.append(residual)
        text = (f"cmyk {' '.join(f'{v:g}' for v in target)} → {target_hex}" if not isinstance(target, str) else target_hex)
        if r["source"]:
            text += f" ({r['source']})"
        table.append({"name": r["name"], "measured": r["measured"], "target_text": text, "restored": restored_hex,
                      "residual": residual})
        if residual > OUTLIER:
            outliers.append({"name": r["name"], "residual_dE_ok": round(residual, 4)})
    outliers.sort(key=lambda o: -o["residual_dE_ok"])
    status, method = ("derived", METHOD) if refs else ("assumed", METHOD_PAPER_ONLY)

    with open(args.tokens, encoding="utf-8") as f:
        T = Tokens(json.load(f))
    source = T.of_type("source.palette.", "color")
    if not source:
        raise SystemExit(f"{args.tokens}: no colour under source.palette.")
    tones, report_tones = {}, {}
    for path in source:
        name = path[len("source.palette."):]
        source_hex = T.resolve(path)[1]
        hex_, clipped = restore(source_hex, model)
        tones[name] = (hex_, clipped)
        report_tones[name] = (source_hex, hex_, clipped)
    if T.errors:
        raise SystemExit(f"{args.tokens}: " + "; ".join(T.errors))

    reason = why_not_restored(residuals, model["references_per_ink"])
    group = build_group(tones, model, residuals, outliers, paper_info, status, method, [r["name"] for r in refs], reason)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "restored.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(group, indent=2, ensure_ascii=False) + "\n")
    with open(os.path.join(args.out, "restore-report.md"), "w", encoding="utf-8") as f:
        f.write(report_text(model, table, outliers, paper_info, report_tones, method, residuals, reason))
    written = ["restored.json", "restore-report.md"]
    if image is not None:
        restored_view(image, model).save(os.path.join(args.out, "restored-view.png"))
        written.append("restored-view.png")
    if args.into:
        with open(args.into, encoding="utf-8") as f:
            data = json.load(f)
        data["restored"] = group["restored"]
        with open(args.into, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        written.append(f"{args.into} (restored)")
    clipped_count = sum(1 for _h, c in tones.values() if c)
    print(f"→ {args.out}: {', '.join(written)} — {len(tones)} tones ({status}), "
          f"{len(outliers)} outliers, {clipped_count} clipped")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
