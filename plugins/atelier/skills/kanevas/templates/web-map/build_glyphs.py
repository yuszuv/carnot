#!/usr/bin/env python3
"""Make the glyphs (`glyphs/<font>/<first>-<last>.pbf`) of {{name}} ({{product}}): the letters the labels of the web map are drawn with. This file belongs to the project: change it.

Needs: Python 3 and numpy (QGIS's Python brings it), and a glyph builder: `build_pbf_glyphs` (cargo install build_pbf_glyphs) or `npx`
(which runs fontnik). Run it with QGIS's Python (`make glyphs` does):

    python3 build_glyphs.py --tokens {{tokens}} --out glyphs [--fonts DIR]

MapLibre asks for text as `glyphs/<font stack>/<range>.pbf`, one folder per font. The folders are named like `text-font` in the style
that build_assets.py writes: "<family> <weight name>" or "<family> <weight name> Italic", from the typography tokens (DejaVu Sans
Regular, DejaVu Sans Bold Italic). This makes one folder for each family and face that a typography token asks for (the first
family of its fontFamily, its fontWeight, its fontStyle). A font file is found in --fonts (every .ttf and .otf below it) or, without
it, among the installed fonts (fc-list when there is one, else the usual font folders of the system). Its family, weight and
slant are read from the file itself (the name table and OS/2 of the font): a condensed face is not a regular one. A font collection
(.ttc) is not read.

A face that is not found is named (`missing font: DejaVu Sans Bold Italic`, exit 1) and the others are made anyway. A folder
that is there is made again. Without a glyph builder it makes nothing and exits 3: build_assets.py then writes the style
without labels (`labels off: no glyph builder`).

The licence of the font goes into its glyph folder too: every file beside the font file whose name begins with LICENSE, LICENCE,
OFL or COPYING (case ignored; a font file is never one), each copy named in a line with the folder it came from. So keep one
folder per font family in --fonts: a licence in a shared folder would go with every font in it. Without one, or with one that
cannot be read, a line says so: `not checked: licence of <font> (…)`; the licence is then yours to find (the installed fonts of
a Linux system keep theirs elsewhere).

Output lines: `glyphs/<font>: <n> ranges` per face, `glyphs/<font>: licence <file> (from <folder>)` per licence copied (or the
not-checked line), `→ <out>: <k> font(s)`. Exit 0; 1 for a missing font or a failed builder; 2 when the tokens cannot be read;
3 without a glyph builder, or when the kanevas scripts are not in SKILL_SCRIPTS below or KANEVAS_SCRIPTS (README.md, *When kanevas moves*).

Licence: the glyphs are a converted copy of the font. See README.md (the OFL rule) before you publish them.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `def f(x: str) -> int:` only annotates types (nothing is enforced), `struct.unpack(">HH", b)` is
`b.unpack("nn")`, `a, b = pair` destructures, and `with … as x:` is a method that yields.
"""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

SKILL_SCRIPTS = os.environ.get("KANEVAS_SCRIPTS") or "{{skill_scripts}}"   # kanevas scripts/; KANEVAS_SCRIPTS overrides it
ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isfile(os.path.join(SKILL_SCRIPTS, "qgis_run.py")):  # kanevas moved (an update): one line, not a traceback
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"kanevas scripts not found at {SKILL_SCRIPTS}: set KANEVAS_SCRIPTS to the scripts/ folder of the installed kanevas")
    sys.exit(3)
sys.path.insert(0, SKILL_SCRIPTS)
import build_assets  # noqa: E402  (its refusal of a 0.x tokens file, so every command says the same)
import qgis_run  # noqa: E402
from qgis_run import Stop  # noqa: E402  (the build stops with an exit code and the lines to say)
import tokens_io  # noqa: E402
import web_style  # noqa: E402  (font_face, face_name, glyph_builder)

NO_BUILDER = ("no glyph builder: install build_pbf_glyphs (cargo install build_pbf_glyphs) or npx (it runs fontnik); "
              "without one the web style has no labels")
FONT_SUFFIXES = (".ttf", ".otf")
LICENCE_NAMES = ("licence", "license", "ofl", "copying")     # how a licence file beside a font begins (LICENSE.txt, OFL.txt)
NORMAL_WIDTH = 5                               # OS/2 usWidthClass of a face that is not condensed or expanded
SYSTEM_FONTS = {                               # where fonts are installed when there is no fc-list
    "win32": [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")],
    "darwin": ["/System/Library/Fonts", "/Library/Fonts", os.path.expanduser("~/Library/Fonts")],
    "linux": ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"), os.path.expanduser("~/.local/share/fonts")],
}


def read_face(path: str):
    """(family names, weight class 100 … 900, width class, italic) of a TrueType or OpenType font file, or None when it is neither or
    cannot be read. The names are those of name IDs 1 and 16 (the family and the typographic family); weight, width and slant come
    from the OS/2 table."""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
            if head[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
                return None
            tables = {}
            directory = f.read(16 * struct.unpack(">H", head[4:6])[0])
            for index in range(len(directory) // 16):
                tag, _, offset, length = struct.unpack(">4sIII", directory[16 * index:16 * index + 16])
                tables[tag] = (offset, length)

            def table(tag: bytes) -> bytes:
                offset, length = tables[tag]
                f.seek(offset)
                return f.read(min(length, 1 << 20))

            names, os2 = table(b"name"), table(b"OS/2")
        _, count, storage = struct.unpack(">HHH", names[:6])
        families = set()
        for index in range(count):
            platform, _, _, name_id, length, offset = struct.unpack(">6H", names[6 + 12 * index:18 + 12 * index])
            if name_id in (1, 16) and platform in (0, 1, 3):
                raw = names[storage + offset:storage + offset + length]
                families.add(raw.decode("mac_roman" if platform == 1 else "utf-16-be", "replace"))
        weight, width = struct.unpack(">HH", os2[4:8])
        selection = struct.unpack(">H", os2[62:64])[0]
        return families, weight, width, bool(selection & 1 or selection & 512)       # fsSelection: italic, oblique
    except (OSError, KeyError, struct.error):
        return None


def candidates(family: str, fonts: str | None) -> list:
    """The font files that may be `family`: all below --fonts, else what fc-list says is of that family, else all in the usual font
    folders. Font collections (.ttc) are left out."""
    if fonts is None and qgis_run.tool("fc-list"):
        pattern = re.sub(r"([\\,:\-])", r"\\\1", family)                         # fontconfig's own escapes in a pattern
        found = subprocess.run([qgis_run.tool("fc-list"), f":family={pattern}", "file"], capture_output=True)
        listed = [line.rsplit(b":", 1)[0].decode("utf-8", "replace").strip() for line in found.stdout.splitlines() if line.strip()]
        return sorted(path for path in listed if path.lower().endswith(FONT_SUFFIXES))
    roots = [fonts] if fonts is not None else SYSTEM_FONTS.get(sys.platform if sys.platform in SYSTEM_FONTS else "linux", [])
    return sorted(os.path.join(here, name) for root in roots if os.path.isdir(root) for here, _, names in os.walk(root)
                  for name in names if name.lower().endswith(FONT_SUFFIXES))


def font_file(family: str, weight: int, italic: bool, fonts: str | None):
    """The path of the font file of that family, weight and slant (a regular width), or None. Of several, the shortest file name."""
    wanted = family.casefold()
    found = []
    for path in candidates(family, fonts):
        face = read_face(path)
        if face and wanted in {name.casefold() for name in face[0]} and face[2] == NORMAL_WIDTH and face[3] == italic \
                and qgis_run.font_weight(face[1]) == weight:
            found.append(path)
    return min(found, key=lambda path: (len(os.path.basename(path)), path)) if found else None


def licence_files(font: str) -> list:
    """The licence files in the folder of the font file: a name that begins with licence, license, ofl or copying (case ignored),
    not a font file itself (LicensePlate.otf). The folder is taken to hold one family: its licences are that font's."""
    folder = os.path.dirname(font)
    return sorted(os.path.join(folder, name) for name in os.listdir(folder)
                  if name.lower().startswith(LICENCE_NAMES) and not name.lower().endswith(FONT_SUFFIXES + (".ttc",))
                  and os.path.isfile(os.path.join(folder, name)))


def copy_licences(font: str, folder: str, label: str, stack: str, log) -> None:
    """Copy the licence files of the font file into the glyph folder, a line for each (`<label>: licence OFL.txt (from
    <folder>)`); a not-checked line when there is none or one cannot be read."""
    licences = licence_files(font)
    if not licences:
        log(f"not checked: licence of {stack} (not found next to the font file)")
    for path in licences:                                          # the glyphs are a copy of the font: its licence goes with them
        try:
            shutil.copy(path, folder)
        except OSError as error:
            log(f"not checked: licence of {stack} ({os.path.basename(path)} cannot be read: {error.strerror or error})")
            continue
        log(f"{label}: licence {os.path.basename(path)} (from {os.path.dirname(path)})")


def faces(T: tokens_io.Tokens) -> list:
    """[(family, weight, italic)] the typography tokens ask for, each once, in the order of the tokens."""
    wanted = (web_style.font_face(token) for token in T.design("typography").values())
    return list(dict.fromkeys(face for face in wanted if face))


def run_builder(builder: tuple, font: str, folder: str, work: str) -> None:
    """Make the glyph files of one font file into `folder`. Stop (1) when the builder fails or writes nothing."""
    name, path = builder
    source, made = os.path.join(work, "font"), os.path.join(work, "made")
    for fresh in (source, made):
        shutil.rmtree(fresh, ignore_errors=True)
        os.makedirs(fresh)
    shutil.copy2(font, source)                                         # alone in its folder: build_pbf_glyphs makes one folder for every font in it
    if name == "build_pbf_glyphs":
        command = [path, source, made]
    else:
        command = [path, "--yes", *web_style.FONTNIK, os.path.join(source, os.path.basename(font)), made]     # fontnik, pinned
    result = subprocess.run(command, capture_output=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).decode("utf-8", "replace").strip().splitlines()
        raise Stop(1, f"error: {name} failed for {font}: {detail[-1] if detail else 'exit ' + str(result.returncode)}")
    inner = [entry for entry in os.listdir(made) if os.path.isdir(os.path.join(made, entry))]
    produced = os.path.join(made, inner[0]) if len(inner) == 1 and not any(e.endswith(".pbf") for e in os.listdir(made)) else made
    if not [entry for entry in os.listdir(produced) if entry.endswith(".pbf")]:
        raise Stop(1, f"error: {name} wrote no .pbf files for {font}")
    shutil.rmtree(folder, ignore_errors=True)
    shutil.move(produced, folder)


def build(T: tokens_io.Tokens, out: str, fonts: str | None, log=print) -> int:
    """Make the glyph folders of every face in `out`; the number made. Stop for no builder (3) or a failed one (1);
    a face with no font file is named and counted (Stop 1 at the end, after the others)."""
    builder = web_style.glyph_builder()
    if builder is None:
        raise Stop(3, NO_BUILDER)
    wanted = faces(T)
    missing, made = [], 0
    with tempfile.TemporaryDirectory(prefix="kanevas-glyphs-") as work:
        for family, weight, italic in wanted:
            stack = web_style.face_name(family, weight, italic)
            font = font_file(family, weight, italic, fonts)
            if font is None:
                missing.append(stack)
                log(f"missing font: {stack}")
                continue
            folder = os.path.join(out, stack)
            os.makedirs(out, exist_ok=True)
            run_builder(builder, font, folder, work)
            made += 1
            label = f"{os.path.basename(out)}/{stack}"
            log(f"{label}: {len([e for e in os.listdir(folder) if e.endswith('.pbf')])} ranges")
            copy_licences(font, folder, label, stack, log)
    if missing:
        raise Stop(1, f"error: {len(missing)} font(s) not found, no glyphs for them: install them or give --fonts DIR with their files")
    return made


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Make the glyphs of the web map's labels (see the top of this file).")
    parser.add_argument("--tokens", default=os.path.join(ROOT, "{{tokens}}"), help="tokens.json (format 1.0), its typography tokens name the fonts (default {{tokens}})")
    parser.add_argument("--out", default=os.path.join(ROOT, "glyphs"), help="the folder of the glyphs (default glyphs/ next to this file)")
    parser.add_argument("--fonts", help="a folder of font files (.ttf, .otf); default: the installed fonts")
    args = parser.parse_args(argv)
    try:
        try:
            T = tokens_io.load(args.tokens)
        except (OSError, ValueError) as error:
            raise Stop(2, f"cannot read {args.tokens}: {error}") from None
        if not T.strict:
            raise Stop(build_assets.refuse(T, args.tokens))
        if args.fonts is not None and not os.path.isdir(args.fonts):
            raise Stop(1, f"error: --fonts {args.fonts} is not a folder")
        made = build(T, args.out, args.fonts)
    except Stop as stop:
        for line in stop.lines:
            print(line)
        return stop.code
    print(f"→ {args.out}: {made} font(s)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
