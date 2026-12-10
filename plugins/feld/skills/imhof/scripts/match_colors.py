#!/usr/bin/env python3
"""Check whether measured colours are already defined somewhere: nearest entries in colour libraries.

Needs: Python 3, numpy.

    python3 match_colors.py tokens.json --out 07-build [--source] [--library my-hks.gpl …] [--no-ral]

Compares every palette tone with the bundled RAL Classic approximations (data/ral-classic.csv) and
with any library you pass (.gpl, .csv with name,hex, .json {name: hex}, .ase with RGB entries).
Distance is ΔE in OKLab. A photo measurement is uncertain by about ΔE_OK 0.01–0.02 and screen
approximations of a standard by more, so:

  close       ΔE_OK ≤ 0.02   worth asking about: probably this colour
  candidate   ΔE_OK ≤ 0.05   possible; check against a fan deck or the publisher's documents
  (nothing)   farther        not defined in these libraries

Near-neutral tones (chroma < 0.03: paper, greys) match many entries of any library; such matches
are marked "neutral — weak evidence".

A match is a hypothesis, not evidence. The tailoring round decides whether the design system adopts
the standard value (status adopted, evidence = library + code), keeps the measured one, or keeps it
with a note ("near RAL 4005, ΔE 0.03").

Output: colour-standards.md (table, best three per tone) and colour-standards.json.

For a Ruby reader: `struct.unpack(">H", data[0:2])` reads a big-endian uint16, like `data.unpack1("n")`.
"""
import argparse
import csv
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import hex_to_rgb, rgb_to_hex, srgb_to_oklab, hex_to_oklch, delta_e_ok  # noqa: E402
from build_tokens import Tokens  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RAL = os.path.join(HERE, "..", "data", "ral-classic.csv")
CLOSE = 0.02
CANDIDATE = 0.05
NEUTRAL = 0.03   # OKLCH chroma below this: whites and greys match half of every library — say so


# ---------------------------------------------------------------- reading libraries

def read_gpl(path: str) -> list:
    entries = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
                rgb = [int(parts[0]) / 255, int(parts[1]) / 255, int(parts[2]) / 255]
                entries.append((" ".join(parts[3:]) or rgb_to_hex(rgb), rgb_to_hex(rgb)))
    return entries


def read_csv(path: str) -> list:
    entries = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = row.get("code") and f"{row['code']} {row.get('name', '')}".strip() or row.get("name")
            entries.append((name, row["hex"].lower()))
    return entries


def read_json(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [(name, value.lower()) for name, value in data.items()]


def read_ase(path: str):
    """Adobe Swatch Exchange: RGB and Gray entries. CMYK and LAB entries are skipped and counted —
    turning them into screen colours needs an ICC profile, not a formula."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"ASEF":
        raise SystemExit(f"{path}: not an ASE file")
    count = struct.unpack(">I", data[8:12])[0]
    position = 12
    entries = []
    skipped = 0
    for _ in range(count):
        block_type, length = struct.unpack(">HI", data[position:position + 6])
        block = data[position + 6:position + 6 + length]
        position += 6 + length
        if block_type != 0x0001:            # group start / end
            continue
        name_length = struct.unpack(">H", block[0:2])[0]
        name = block[2:2 + 2 * name_length].decode("utf-16-be").rstrip("\x00")
        model_at = 2 + 2 * name_length
        model = block[model_at:model_at + 4].decode("ascii")
        values_at = model_at + 4
        if model == "RGB ":
            rgb = struct.unpack(">fff", block[values_at:values_at + 12])
            entries.append((name, rgb_to_hex(list(rgb))))
        elif model == "Gray":
            grey = struct.unpack(">f", block[values_at:values_at + 4])[0]
            entries.append((name, rgb_to_hex([grey, grey, grey])))
        else:
            skipped += 1
    return entries, skipped


def read_library(path: str):
    """→ (entries [(name, hex)], skipped count)."""
    extension = os.path.splitext(path)[1].lower()
    if extension == ".gpl":
        return read_gpl(path), 0
    if extension == ".csv":
        return read_csv(path), 0
    if extension == ".json":
        return read_json(path), 0
    if extension == ".ase":
        return read_ase(path)
    raise SystemExit(f"{path}: unknown library format (use .gpl, .csv, .json or .ase)")


# ---------------------------------------------------------------- matching

def hue_conflict(hex_a: str, hex_b: str) -> bool:
    """Not the same colour, however close the OKLab distance: a coloured tone against a grey (less
    than half its chroma), or two coloured tones more than 35° of hue apart (dark violet ≠ black green)."""
    _l1, c1, h1 = hex_to_oklch(hex_a)
    _l2, c2, h2 = hex_to_oklch(hex_b)
    if c1 >= 0.03 and c2 < c1 / 2:          # a coloured tone against a grey
        return True
    if c2 >= 0.03 and c1 < c2 / 2:
        return True
    if c1 < 0.03 or c2 < 0.03:
        return False
    difference = abs(h1 - h2) % 360
    return min(difference, 360 - difference) > 35


def best_matches(tone_hex: str, libraries: dict, count: int = 3) -> list:
    tone = srgb_to_oklab(hex_to_rgb(tone_hex))
    found = []
    for library, entries in libraries.items():
        for name, entry_hex in entries:
            if hue_conflict(tone_hex, entry_hex):
                continue
            distance = delta_e_ok(tone, srgb_to_oklab(hex_to_rgb(entry_hex)))
            found.append({"library": library, "name": name, "hex": entry_hex, "delta_e": round(distance, 4)})
    found.sort(key=lambda match: match["delta_e"])
    return found[:count]


def verdict(distance: float) -> str:
    if distance <= CLOSE:
        return "close"
    if distance <= CANDIDATE:
        return "candidate"
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tokens")
    parser.add_argument("--out", required=True)
    parser.add_argument("--source", action="store_true", help='check the "source" palette instead of the design system')
    parser.add_argument("--library", action="append", default=[], help="a colour library you own (repeatable)")
    parser.add_argument("--no-ral", action="store_true", help="do not use the bundled RAL Classic approximations")
    args = parser.parse_args()

    libraries = {}
    notes = []
    if not args.no_ral:
        libraries["RAL Classic (approx.)"] = read_csv(RAL)
    for path in args.library:
        entries, skipped = read_library(path)
        libraries[os.path.basename(path)] = entries
        if skipped:
            notes.append(f"{os.path.basename(path)}: {skipped} CMYK/LAB entries skipped (need an ICC profile)")

    with open(args.tokens, encoding="utf-8") as f:
        T = Tokens(json.load(f))
    prefix = "source.palette." if args.source else "palette."
    rows = []
    for path in T.of_type(prefix, "color"):
        tone_hex = T.resolve(path)[1]
        matches = best_matches(tone_hex, libraries)
        found = verdict(matches[0]["delta_e"]) if matches else ""
        if found and hex_to_oklch(tone_hex)[1] < NEUTRAL:
            found += " (neutral — weak evidence)"
        rows.append({"token": path, "hex": tone_hex, "matches": matches, "verdict": found})

    lines = ["# Colour standards check", "",
             "_a match is a hypothesis — confirm with the publisher's documents or a fan deck before adopting_", "",
             "Libraries: " + ", ".join(f"{name} ({len(entries)})" for name, entries in libraries.items()), ""]
    lines += [f"- {note}" for note in notes]
    lines += ["", "| tone | measured | verdict | nearest (ΔE_OK) |", "|---|---|---|---|"]
    for row in rows:
        nearest = " · ".join(f"{m['name']} {m['hex']} ({m['delta_e']:.3f})" for m in row["matches"])
        lines.append(f"| {row['token']} | {row['hex']} | {row['verdict'] or '—'} | {nearest} |")
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "colour-standards.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(args.out, "colour-standards.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    close = sum(1 for row in rows if row["verdict"].startswith("close"))
    candidates = sum(1 for row in rows if row["verdict"].startswith("candidate"))
    print(f"→ {args.out}/colour-standards.md — {len(rows)} tones: {close} close, {candidates} candidates")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
