# imhof

A skill that turns a map source — phone photos of a town map, a scan of a historic atlas, a
QGIS/MapLibre style, an official catalogue or open data — into your own cartographic design system,
and ends with a prompt that builds the actual map. `SKILL.md` is what Claude reads; this README is
for people.

The skill is named after Eduard Imhof (1895–1986), the Swiss cartographer whose systematic,
rule-based approach to map design (colour, relief, lettering) it follows.

## What's new in 0.10

- Stage 6b, the probe: before the handover kanevas builds a small piece of real data per product; what it finds
  about the style goes back into the tailoring rounds (`references/probe.md`). Without kanevas the probe stays at
  specimens and showcase.
- A short handover for a product kanevas builds (`assets/handover/kanevas-kickoff.md`); the long Claude Code kickoff
  stays for everything else.
- `pattern` layers and `special` symbols also reach the QGIS style library, and `maplibre-sizes.json` holds the
  MapLibre sizes from the zoom rule.
- **Behaviour change:** a `pattern` layer in a point symbol is now an error in `build_tokens.py --check`
  (before: drawn as a circle). A format 1.0 file that has one turns red.
- `tokens_io.py`, `map_assets.py` and `colorspace.py` are shared byte for byte with the new skill kanevas
  (`tests/test_shared_copies.py` in the repo root checks it). A project that copies `build_tokens.py` into its own
  `tools/` needs those three files next to it.

## What's new in 0.9

- Format 1.0: `formatVersion`, a `group` and `order` on every symbol, `pattern` layers and `form: special`
  symbols with their own SVG. A file without `formatVersion` still runs as 0.x: the new requirements are
  warnings, see `references/tokens-format.md`, *Changes from 0.x*.
- `build_tokens.py --check` also tests products, content classes, print, the screen zoom rule and the
  greyscale reading of tints, touching areas and line classes.
- `build_specimens.py`: one card per legend group with chapter prefixes (`B0_Palette` …), every
  `preview.html` under 256 KB, README tables from `gen` markers. `--size-family` now defaults to
  `dimensions`.
- `frame_fit.py --world` fits world projections; `measure.py` gains `width`, `streets` and `ruler`.
- New eval `format-migration`.

## What's new in 0.8

- One workflow per source kind: photo, scan, vector SVG/PDF, catalogue or text brief, data first.
- `read_vector.py` reads colours, strokes and type from SVG and (with the optional `pdfplumber`) vector PDF,
  in the file's own colour space, CMYK and spot colours included.
- Stage 1b `restore_colors.py` restores faded colours from references in the image; the restored values
  stay in `restored.palette.*`, `source.palette` is never touched.
- Glare fusion: `mosaic.py --deglare` joins several photos of one sheet without the reflections.
- `rectify.py` falls back to manual `--corners` (exit code 3) when it finds no corners.
- New tailoring rounds (1–10) with a catalogue round, pictures before visual questions, assumptions
  confirmed per legend group; `compare_variants.py` puts variants side by side.
- The attribution line goes verbatim into every output.

## Install

From the carnot marketplace, as part of the `atelier` plugin:

    /plugin install atelier@carnot

Or copy this folder to `~/.claude/skills/imhof/`; Claude Code finds it there. The
Claude app takes a package built from the same folder (`make package`, upload the resulting zip).

```bash
cd <this folder>
make deps        # numpy and pillow importable? (all that vector and data sources need)
make deps-images # opencv with SIFT, scikit-learn, scikit-image importable? (photo and scan stages)
make venv        # only if not: a virtualenv under ${XDG_CACHE_HOME:-$HOME/.cache}/imhof/venv (override: VENV=…); Arch packages: see requirements.txt
make test        # unit tests, seconds
make synthetic   # pipeline on the synthetic photos (normal, glare, faded) against the known truth, about 40 seconds
make package     # dist/imhof.skill for the Claude app
make version     # the stamp a run gets: `version` in ../../.claude-plugin/plugin.json, else `unversioned`
```

### Windows 11

Windows has no `make` and calls Python `python` or `py`, not `python3`. Steps:

1. Install Claude Code for Windows as Anthropic's setup guide describes, and Python 3.12 or newer from
   python.org.
2. In Claude Code: `/plugin marketplace add yuszuv/carnot`, then `/plugin install atelier@carnot`.
3. In PowerShell, a virtualenv with the packages:

   ```powershell
   $versions = Get-ChildItem "$env:USERPROFILE\.claude\plugins\cache\carnot\atelier" | Sort-Object { [version]$_.Name }
   $skill = Join-Path $versions[-1].FullName "skills\imhof"
   python -m venv "$env:LOCALAPPDATA\imhof\venv"
   & "$env:LOCALAPPDATA\imhof\venv\Scripts\python" -m pip install -r "$skill\requirements.txt"
   ```

   Vector styles and data-first sources need only numpy and Pillow; the rest is for photos and scans.
4. Check it: `cd $skill`, then `& "$env:LOCALAPPDATA\imhof\venv\Scripts\python" -m unittest discover -s tests`.
5. Tell Claude in the first run where the virtualenv is (`%LOCALAPPDATA%\imhof\venv`).

The scripts read, write and print UTF-8 themselves (since feld 0.7.1), so no `PYTHONUTF8` setting is
needed. This was checked on Linux under an ASCII locale, which is stricter than Windows' cp1252, but has
not yet run on a Windows machine; reports welcome.

## Use it

In Claude Code (main place) or the Claude app, just talk:

- „hier sind Fotos von einem Stadtplan — mach ein Design System draus“
- „bau den Look vom Andrees 1912 in QGIS nach“
- „ich will eine Landnutzungskarte aus CLC, entwickel den Stil aus den Daten“

Claude works through the stages and asks you in rounds in between. What you get:

| you get | where |
|---|---|
| `tokens.json` (DTCG) — the single source: what the source has, what you chose, every decision | work folder, later `project/tools/` |
| QGIS style library, `.gpl` palette, MapLibre colour table, Typst tokens, report | `07-build/` |
| reference board: the source with every measurement located | `07-build/reference-board.jpg` (copy it to `<dir>/project/assets/` before `build_specimens.py --board assets/reference-board.jpg`) |
| Design System: artifact (type *Design System*, which only some Claude environments offer; elsewhere one self-contained `project/preview.html` page, or `project/` stays local) | claude.ai / work folder |
| probe findings (stage 6b) | `work/<project>/probe/findings.md` |
| handover: kanevas kickoff (or the long Claude Code kickoff + config), Claude Design brief, Figma import notes | `project/tools/handover/` and the last reply |

## Benchmark

Headless runs with Claude Code, from an empty folder under `${TMPDIR:-/tmp}/imhof-bench/`, scripted answers,
nothing published. The benchmark uses six photos of a Neuruppin town-map leaflet. That leaflet is a
protected work, so the photos are **not part of this skill**: take your own photos of a town-map
leaflet and point `$IMHOF_PHOTOS` (or `-p`) at the folder; there is no default path.

Alternatively keep a private test bench and set `IMHOF_PRUEFSTAND` to its folder. The photos of a benchmark live in
`$IMHOF_PRUEFSTAND/<name>/photos/` (`<name>` is `-n`, default `neuruppin`); next to them you may keep
`expected/` and `runs/` as you like. The photo folder comes from `-p`, else `$IMHOF_PHOTOS`, else
`$IMHOF_PRUEFSTAND/<name>/photos`. If it does not exist, `bench.sh` names the path it checked.

```bash
make bench ARGS="-p \"$IMHOF_PHOTOS\""          # folder with your photos
make bench ARGS="-p \"$IMHOF_PHOTOS\" -m opus"  # another model
column -t -s $'\t' "${IMHOF_BENCH_ROOT:-${TMPDIR:-/tmp}/imhof-bench}/runs-neuruppin.tsv"   # all runs side by side
```

`bench/bench.sh` copies the photos, runs `claude -p "/imhof benchmark neuruppin photos/ <run>"`
with fixed permissions, and appends one line (version, model, minutes, cost, key values, questions,
assumptions, check results, deviations) to `runs-neuruppin.tsv` next to the runs (never into the skill folder). The run itself
follows `evals/neuruppin-benchmark/benchmark.md` and leaves `run-report.json` / `.md` in its folder. Score the
things a machine cannot judge in `scorecard.md`. Interactive runs (you answer the rounds, the
artifact gets published): start `claude` yourself in an empty folder and type
`benchmark neuruppin <photo-folder> interactive publish`.

Raise the plugin version before you benchmark a change worth comparing, so the stamp means something.

## Review process for the skill

Cheapest first:

1. `make test` after every script change. It includes the token format: `tests/fixtures/format-1-0.json` must pass
   `build_tokens.py --check` as a 1.0 file, and `tests/fixtures/tailored.json`, a 0.x file, must still pass,
   with a warning "(required from format 1.0)" for each 1.0 requirement it lacks (`tests/test_format.py`).
2. `make synthetic` after changing an image script (about 40 seconds). The synthetic photos (`evals/synthetic-phone-photos/files/`) are rendered from a drawn map fragment: geometry and labels are invented; only the style imitates a town-map leaflet. It runs three passes against the known truth:
   - normal: buildings, courtyards, water and solid within the colour limits;
   - glare: three copies of the overview with a reflection each, fused with `mosaic.py --deglare`; same limits, at most 0.5 % glare left;
   - faded: bleached photos (`evals/faded-photo-restore/files/`) with paper, solid and water as references; after `restore_colors.py` buildings and courtyards lie within ΔE_OK 0.05 of the truth and closer to it than unrestored.
3. Scenario evals (`evals/*/`) with skill-creator after changing `SKILL.md` or a reference — each a
   prompt in your voice, files, and graders; ideally with and without the skill (a RED run
   shows what goes wrong without it, a GREEN run that the skill fixes it).
   Cases: `synthetic-phone-photos`, `maplibre-style-source`, `vector-svg-source` (an invented SVG map read with
   `read_vector.py`), `text-brief` (variants before the choice, all assumed), `faded-photo-restore` (references,
   restored palette, measured / restored / stronger) and `data-first-clc`.
4. `make bench` for the real photos; compare `runs-neuruppin.tsv` across versions.

After a real run: write what you learned into `references/findings.md` (keep / avoid), and if it
changes a rule into `SKILL.md`; add a grader so it stays fixed.

## Diagrams

### The stages

```mermaid
flowchart TD
    S0["0 · settle<br/>source type · products · scope · rights · geometry"] --> SW{"switch<br/>by source type"}
    SW -- "photo · scan · drawn map" --> S1["1 · prepare images<br/>inventory → rectify → mosaic (deglare) → enhance"]
    S1 --> S1B["1b · restore faded colours<br/>optional, references.csv"]
    S1 --> S2
    S1B --> S2["2 · analyse<br/>colours · strokes · symbols · type · visual language"]
    SW -- "vector PDF · SVG" --> RV["read_vector<br/>adopted"] --> S2
    SW -. "image without a map<br/>(prepared like a scan where measured)" .-> S1
    SW -- "vector style · catalogue" --> S3
    SW -- "text brief" --> TB["variants<br/>all assumed"] --> S3
    SW -- "open data (OSM, CLC, DEM)" --> S4
    S2 --> S3["3 · source into tokens.json<br/>+ steps · reference board · colour standards"]
    S3 --> S4{{"4 · tailoring rounds<br/>with you"}}
    S4 --> S5["5 · design system in tokens.json<br/>build_tokens --check"]
    S5 --> S6["6 · Design System<br/>artifact or local project/"]
    S6 --> S6B["6b · probe on real data<br/>kanevas, or specimens and showcase"]
    S6B --> S7["7 · handover"]
    S6B -. "finding about the style" .-> S4
    S7 --> MAP(["Claude Code<br/>builds the map (kanevas)"])
    S7 --> CD(["Claude Design<br/>leaflet · poster · cover"])
    S7 --> FG(["Figma<br/>tokens import"])
    S4 -. "visual choice" .-> DA["Design artifact<br/>variants side by side"]
    DA -. answer .-> S4
    S5 -. "check fails" .-> S4
```

### What lives in tokens.json

```mermaid
classDiagram
    direction TB
    class TokensJson {
      $extensions.de_sternprodukt
    }
    class Meta {
      formatVersion = "1.0"
      name, prefix, qgisPrefix
      source: title, rights, capture
      map: geometry, scale, projection
      assumptions[]
    }
    class Contract {
      content: class → label, symbol, legend, data
      print: paper, ground, greyscale
      screen.zoom: reference, pxPerMm, perZoom
      legendGroups · relief · inset
    }
    class Tailoring {
      brief: purpose, audience, data, handover
      brief.products[]: name, medium, tool, format, scale, extent
      decisions[]
    }
    class Decision {
      from: source path
      decision: keep | adapt | drop | add
      to: design path
      by: user | assumption
      reason
    }
    class Source {
      palette · size · typography · symbol
      status: measured | derived | adopted
    }
    class DesignSystem {
      palette · role · size · typography · symbol
    }
    class Step {
      size.stroke.thin = 0.35 mm, widthMeaning stroke
      size.clearance.thin = 0.1 mm, widthMeaning clearance-per-side
      status derived, evidence = members
    }
    class Symbol {
      form: line | area | point | special | label
      group, order
      touches[] (areas)
      svg, size (special)
      layers[] bottom → top
    }
    class Layer {
      kind: line | casing | fill | hatch | marker | ticks | pattern
      width = alias to a step (casing: clearance)
      color = alias to a role
    }
    TokensJson *-- Meta
    Meta *-- Contract
    Meta *-- Tailoring
    Contract ..> Symbol : content.symbol
    Tailoring *-- "many" Decision
    TokensJson *-- Source
    TokensJson *-- DesignSystem
    Decision ..> Source : from
    Decision ..> DesignSystem : to
    DesignSystem *-- "many" Step
    DesignSystem *-- "many" Symbol
    Symbol *-- "many" Layer
    Layer ..> Step : alias
    DesignSystem ..> Source : kept tones alias
```

### One tailoring round

```mermaid
sequenceDiagram
    actor User
    participant C as Claude
    participant S as scripts
    participant A as Design artifact
    C->>S: build_tokens (source) · steps.py · reference_board.py · match_colors.py
    S-->>C: report.md · steps.md · reference-board.jpg · colour-standards.md
    opt choice is visual
        C->>S: compare_variants (variants in the same crop)
        S-->>C: comparison picture
        C->>A: or variants as the same map fragment
    end
    C->>User: board + steps + picture first, then up to 4 questions, recommendation first
    User-->>C: answers (or "rest as recommended")
    C->>C: decisions into tokens.json (by user / assumption), round into findings.md
    C->>S: build_tokens (no --check until stage 5)
    S-->>C: report: only decisions waiting for stage 5 open → next round
    Note over C,S: after the close: stage 5 writes the design system, build_tokens --check
```

### From tokens.json to the tools

```mermaid
flowchart LR
    T[("tokens.json<br/>DTCG")] --> BT["build_tokens.py --check"]
    BT --> CSS[tokens.css]
    BT --> GPL[palette.gpl]
    BT --> QX[qgis-symbols.xml]
    BT --> ML[maplibre-colors.json]
    BT --> TY[tokens.typ]
    BT --> RP[report.md]
    T --> BS["build_specimens.py"]
    BS --> DS["Design System artifact<br/>list tokens + specimens"]
    QX --> Q["QGIS project<br/>(generated by the kickoff)"]
    ML --> W["MapLibre style template"]
    TY --> P["Typst print layout"]
```
