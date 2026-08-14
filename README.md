# carnot — personal Claude marketplace

A personal plugin marketplace for Claude Code / Cowork. It contains the
**`hof-skills`** plugin with geodata and farm skills for QGIS 4 / QField
Coral Sea. (Skill content is in German — that's the working language of the
domain; the repo scaffolding here is in English.)

**Team members / non-technical users:** see **[ANLEITUNG.md](ANLEITUNG.md)** — a
simple, step-by-step guide in German for installing and using the skill.

## Layout

```
carnot/
├── .claude-plugin/marketplace.json     # catalog: lists the plugins
└── plugins/
    └── hof-skills/
        ├── .claude-plugin/plugin.json  # plugin manifest
        └── skills/
            └── geodaten-quellen/       # one skill (SKILL.md + references/ + scripts/)
```

## Share across machines (Git)

```sh
cd ~/137/carnot
git init && git add -A && git commit -m "init: carnot marketplace + geodaten-quellen"
git remote add origin git@github.com:yuszuv/carnot.git
git push -u origin main
```

## Install (on any machine)

In Claude Code / Cowork:

```
/plugin marketplace add yuszuv/carnot        # or local: /plugin marketplace add ~/137/carnot
/plugin install hof-skills@carnot
```

Update after changes: `git push`, then `/plugin marketplace update` +
`/plugin update hof-skills@carnot`.

## Add more skills

Drop new skills as subfolders under `plugins/hof-skills/skills/<name>/`, each with
a `SKILL.md` (plus optional `references/` and `scripts/`). Claude Code discovers
them automatically. Existing skills (kartengestaltung, agrarantrag-bb-gis,
feldbegehung, …) can move in here too.

## Notes

- Desktop only: plugin marketplaces are a Claude Code / Cowork feature
  (macOS/Linux/Windows). The Claude mobile app does not install marketplaces.
- The install cache lives under `~/.claude/plugins` and is managed by Claude —
  do not edit it by hand; this repo is the source of truth.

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

## Contributing & releasing

Git is the source of truth; the copy uploaded into Claude is just a deployment.

1. Branch, edit under `plugins/hof-skills/skills/<skill>/`, open a PR, review, merge.
2. Rebuild the upload zip (skill folder must be the zip root):
   ```sh
   cd plugins/hof-skills/skills
   zip -r geodaten-quellen.zip geodaten-quellen
   ```
3. Publish that zip as a GitHub Release so non-technical teammates can grab it.
4. Everyone updates: Cowork users re-upload the zip via **Customize → Skills →
   Upload**; Claude Code users run `/plugin marketplace update carnot` +
   `/plugin update hof-skills@carnot`.

Don't edit the in-app copy and forget it — round-trip changes back into this repo.

## Security note

The skills bundle small scripts under `scripts/` that fetch from **public** data
services (OpenStreetMap/Overpass, Nominatim geocoding, official WFS endpoints).
No secrets, no credentials — and none should ever be committed. Review any skill's
files before enabling it, especially scripts and dependencies.

## License

MIT — see [LICENSE](LICENSE). Note that the *geodata* the skill points to (BKG,
LGB, DWD, BfN, EEA, OSM, Copernicus, …) carries its own licenses (dl-de/by-2-0,
CC BY, ODbL, …); those are noted in the `references/` files. The MIT license
covers only the skill code and docs in this repo.
