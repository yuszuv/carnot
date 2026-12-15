# Probe mode (imhof stage 6b)

imhof calls the probe before its handover, so the style meets real data while it can still change. The probe runs
workflow stages 1–5 (scaffold, data, assets, build, check) for **one area per product**, with no proof folder, no
tutorial and no handover. Its result is a list of findings that imhof turns into tailoring questions (back to its
stage 4). The probe never changes `tokens.json`.

## Where

Everything stays in imhof's work folder, beside its stages:

```
work/<project>/tokens.json            imhof's file (with symbols/ beside it): read, never written
work/<project>/probe/
  data/prepared/                      the probe's data, only the areas
  <product>/                          one project per product (scaffold --out probe/<product>)
  findings.md                         the result
```

From `work/<project>/`: `python3 "$S/scaffold.py" --template … --tokens tokens.json --product <name> --name probe-<product> --out probe/<product>`;
the project then reaches the tokens as `../../tokens.json`.

## A product without format or scale

imhof writes a product's `format` and `scale` only as the user or the data said them, so a brief can leave them empty
or `open`, and `scaffold.py` refuses such a product (`product '<name>' has no format: …`). Ask first: format and scale
are the round-1 brief question (imhof's `references/tailoring.md`, *Round rules*). With nobody to ask, take the working
format and scale from `assumptions` of the tokens and give them to the scaffold: `--format "A4 landscape" --scale 1:25000`
(a screen product: `--scale "zoom 12 to 16"`). The tokens stay as they are; the scaffold names each value
(`format "…" from --format, not from the brief: record it as an assumption`), and that line goes into `findings.md` as an
assumption, with the product's heading showing the values. When `assumptions` has none either, skip the product and write
`probe: <product> skipped, no format/scale in the brief` into `findings.md` and the reply.

## The area

Per product one bounding box `xmin,ymin,xmax,ymax` in the project CRS, chosen where the map is hardest: the densest
part (a town centre with its roads, names and water), and where the most content classes meet. Ask the user for the
place when imhof's brief does not name one. For a sheet, a box about a quarter of the page at the product's scale is
enough; for a web map, a few tiles at the middle zoom. With nobody to ask, take the densest part of the data (most
features and most content classes in one box); data smaller than that box is probed whole, when its extent fits the page.

## Per product

1. **Scaffold** into `probe/<product>`.
2. **Data** for the box only: point each stub's `file:` at `../data/prepared/<id>.gpkg` (the stub writes
   `data/prepared/<id>.gpkg` inside the product folder; `file:` is resolved against the folder of `data-sources.yaml`),
   `fetch` with the box (`ogr2ogr -spat xmin ymin xmax ymax`, an Overpass bbox, a WFS `BBOX`), `project.extent` = the
   box, floors low (the box is small), then `make floors` and `make check`.
3. **Assets** with the build (build stage 2, `make style`).
4. **Build.** Sheet: build stages 1–5 (`make stage1` … `make stage5`; the page is the product's format, with the box at
   its scale), and `python3 build_project.py --stage 3 --bbox xmin,ymin,xmax,ymax` (`make probe BBOX=…`) for a closer
   look at the densest part. Web map: `make style`, `make tiles`, `make glyphs`; no viewer without `make vendor` and a
   browser, so say that.
5. **Check:** the test sheet (build stage 5), `check_symbols.py`, `greyscale_report.py` for print products, as in
   SKILL.md stage 5.

## `findings.md`

One section per product, then one list of proposals:

```markdown
# Probe: <project>, <date>

## <product> (<template>, <format>, <scale>), box <xmin,ymin,xmax,ymax>

| check | command | exit | lines that matter |
|---|---|---|---|
| floors and data | make floors; make check | 0 | … |
| build stages 1–5 | make stage5 | 0 | else: 3 feature(s) in landcover · wrote export/testsheet.md (13 checked, 1 failed, 0 not checked) |
| test sheet | export/testsheet.md | – | FAIL …; not checked … |
| symbols | check_symbols.py | 0 | ink 3.5 mm against 4 mm in the token: … |
| greyscale | greyscale_report.py | 0 | greyscale: wood and heath merge … |

Images: stages/5.png, export/<name>.png

## Proposals for the tailoring

- <finding> → <proposed decision: adapt / add / keep, with the token path>
```

Copy the lines as the tools print them; each finding gets one proposal, and a finding that is about the data, not the
style, says so (it is no tailoring question).

## Without QGIS

When `qgis_run.py env` exits 3 (the Claude app, a sandbox), the probe does what runs without it and lists the rest:

`make` and `qgis_run.py run` stop with exit 3 there, so call the scripts directly, from the product folder:

- `python3 "$S/build_assets.py" ../../tokens.json --out design/build --data-sources data-sources.yaml`: library,
  palette, MapLibre style, variables, fonts; the line `not built without QGIS: …` goes into `findings.md`.
- When the Python has `osgeo` and PyYAML: `python3 "$S/datasources.py" data-sources.yaml --tokens ../../tokens.json --check`,
  `python3 "$S/check_floors.py" data-sources.yaml`,
  `python3 "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens ../../tokens.json --out greyscale-report.md`,
  and for a web map `python3 build_tiles.py --data-sources data-sources.yaml --out tiles` (needs the PMTiles driver).
- `findings.md` then starts with `no test print and no QGIS check in this run` and names what was not checked: the
  layer styles, the project and its stages, the test sheet, the symbol check, and the tiles when GDAL has no PMTiles driver.
