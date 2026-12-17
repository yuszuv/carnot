# carnot

A public collection of my claude code skills, published as a plugin marketplace. 

The skill content is in German, because that is the working language of the domain; `imhof` is the
exception and is written in English (see [docs/entscheidungen.md](docs/entscheidungen.md)). The repo
scaffolding (this README, the manifests) is in English.

## Plugins

| Plugin | Status | What it is for |
|---|---|---|
| `feld` | available | Subject matter: `geodaten-quellen` (open geodata for QGIS and QField), `statistik-quellen` (official statistics joined to geometry), `betriebsprofil` (a farm profile and status sheet, gathered in conversation rounds, as input for farm-specific advice skills), four skills that read that profile: `duengeberatung` (fertilisation advice), `braugerste-beratung` (malting barley), `agrarantrag-bb-gis` (the Brandenburg farm subsidy application with QGIS and QField), `bodenprobenverfahren-aufnehmen` (adding a lab method to a soil sample pipeline), plus `feldbegehung` (field surveys with QField), and three writing skills with sourcing rules: `feldbotanik` (wild plants), `regenerativer-ackerbau` (arable farming and soil), `nutzhanf` (industrial hemp). |
| `atelier` | available | Map and image design: `imhof` (distils a documented map style from a source), `kanevas` (builds a map in that style: QGIS project with print layout, or MapLibre web map) and `bildlook` (whether and which image, and how it looks). |
| `werkbank` | available | Ways of working: `wiggum` (capture a note verbatim before it gets lost) and `rebase-refactor` (clean up a series of AI-generated commits one by one). Project setup (`betonplatte`) is planned. |

The full map of planned skills is in [docs/landkarte.md](docs/landkarte.md).

## Install

In Claude Code:

```
/plugin marketplace add yuszuv/carnot
/plugin install feld@carnot
/plugin install atelier@carnot
/plugin install werkbank@carnot
```

Install only the plugin you need. Update later with `/plugin marketplace update carnot` and
`/plugin update feld@carnot` (or `atelier@carnot`, `werkbank@carnot`).

## Use a single skill

Every skill is a self-contained folder. Copy it to `~/.claude/skills/` (all projects) or to
`<project>/.claude/skills/` (one project):

```sh
git clone https://github.com/yuszuv/carnot.git
cp -r carnot/plugins/feld/skills/geodaten-quellen ~/.claude/skills/
```

`feldbotanik`, `regenerativer-ackerbau` and `nutzhanf` share the folder `_landwissen` and point
to each other's references; copy all four folders if you want those links to work.

## Python packages for `imhof`

`imhof` ships Python scripts. They need Python 3 and, depending on the stage:

- core (tokens, steps, reference board): `numpy`, `Pillow`;
- photo and scan stages: OpenCV >= 4.4 (the mosaic needs the build with SIFT), plus
  `scikit-learn` (colours) and `scikit-image` (stroke widths);
- vector PDF sources (optional): `pdfplumber`; SVG needs nothing extra.

Vector styles, SVG and data-first sources need none of the photo packages. The skill's own
`requirements.txt` and `make venv` set up a virtualenv; on Arch Linux the distribution packages work too.
On Windows 11, see [the imhof README](plugins/atelier/skills/imhof/README.md#windows-11).

## Develop

Test against your local clone, without pushing. From the root of the clone:

```sh
claude --plugin-dir plugins/feld
```

This loads the plugin from the working tree for that session (`plugins/atelier` and `plugins/werkbank` likewise).
Edit, restart, try again.

Before a skill moves in, it has to pass the checklist in [docs/einzug.md](docs/einzug.md).
A change that should reach users bumps the version in the plugin's
`.claude-plugin/plugin.json` and gets an entry in the plugin's `CHANGELOG.md`.

## Project docs

All in German:

- [docs/landkarte.md](docs/landkarte.md): which skills and plugins there should be, their boundaries and status.
- [docs/ideen.md](docs/ideen.md): ideas and findings that are not decided or built yet.
- [plugins/feld/CHANGELOG.md](plugins/feld/CHANGELOG.md),
  [plugins/atelier/CHANGELOG.md](plugins/atelier/CHANGELOG.md) and
  [plugins/werkbank/CHANGELOG.md](plugins/werkbank/CHANGELOG.md): what changed, per plugin and version.
- [docs/entscheidungen.md](docs/entscheidungen.md): why things are the way they are.

## Why "carnot"?

Named after Sadi Carnot, whose cycle sets the ceiling for how well any heat
engine can turn heat into work: η = 1 − T_cold/T_hot — always below 100%, since
T_cold = 0 K is unreachable. Fitting for a toolkit: the theoretical optimum you
aim at but never quite reach.

The twist: run the cycle backwards as a heat *pump* and its figure of merit is
the COP = T_hot/(T_hot − T_cold). As the temperature difference goes to zero the
COP diverges to infinity — no 100% ceiling at all. Moving heat across no gradient
costs almost no work (in the ideal, reversible limit). So depending on which way
you run it, Carnot is either the hard limit you can't beat or the free lunch that
runs away to infinity. A good motto for tooling that should do a lot with little.

## Security note

The skills bundle small scripts under `scripts/`. Those of `geodaten-quellen` fetch from
**public** data services (OpenStreetMap/Overpass, Nominatim geocoding, official WFS endpoints);
those of `imhof` run locally on your images and token files and read and write only the paths
you give them (plus the project folder they build), without network access; those of `kanevas` run locally
on your data and need QGIS 4; the network is touched only by `make vendor` (MapLibre GL JS and pmtiles.js, pinned
and checksummed), by the first `npx` call (two pinned npm packages) after asking you, and by the `fetch` commands
you write into `data-sources.yaml` (`make fetch` and `make prepare` run those commands and QGIS models in your project folder).
`make evidence` starts a local server and a headless Chromium in a throwaway profile to screenshot the web map. `nn_check.py` of
`agrarantrag-bb-gis` reads a local export folder and prints a report, without network access. No secrets, no
credentials, and none should ever be committed. Review any skill's files before enabling it,
especially scripts and dependencies, including the Python packages above.

## License

MIT, see [LICENSE](LICENSE). Note that the *geodata* the skills point to (BKG,
LGB, DWD, BfN, EEA, OSM, Copernicus, ...) carries its own licenses (dl-de/by-2-0,
CC BY, ODbL, ...); those are noted in the `references/` files of each skill. The MIT license
covers only the skill code and docs in this repo.
