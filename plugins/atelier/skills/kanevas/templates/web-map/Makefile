# {{name}} ({{product}}, {{format}}, {{scale}}) — the steps of the web map, from the folder of this file
#
#   make check     data-sources.yaml against the tokens (layers, classes, fields, floors given)
#   make floors    the feature counts of every layer against its floor (AFTER=fetch|prepare for one step)
#   make fetch     the `fetch` step of every layer of data-sources.yaml (LAYER=<id> for one), then its floor
#   make prepare   the `prepare` step the same way: shell text or the processing model models/prepare_layer.model3 (LAYER=<id> for one)
#   make vendor    fetch MapLibre GL JS and pmtiles.js into vendor/ (pinned versions, SHA-256 checked)
#   make style     design/build/: the MapLibre style maplibre-style.json, the sprite, the palette, the variables
#   make tiles     tiles/<project.name>.pmtiles from the prepared data (zoom of the product: PRODUCT_ZOOM in build_tiles.py);
#                  ENGINE=auto|gdal|tippecanoe (default auto: tippecanoe when it is installed, else GDAL's PMTiles driver)
#   make glyphs    glyphs/<font stack>/<range>.pbf for the labels (FONTS=folder of the font files, else the installed fonts)
#   make web       vendor, style, tiles and glyphs in turn
#   make serve     the viewer at http://127.0.0.1:8000/ (PORT=8000), with the byte ranges the tiles need
#   make evidence  screenshots of the viewer with headless Chromium at the lowest, middle and highest zoom → evidence/
#                  (needs vendor, style and tiles; without Chromium: not checked)
#
# The kanevas scripts are run with QGIS's Python (qgis_run.py finds it). Nothing here writes outside design/build/, tiles/, glyphs/, vendor/ and evidence/.
# KANEVAS_SCRIPTS=<scripts/ of the installed kanevas> when kanevas has moved (an update, another machine): see README.md.

PY      ?= python3
PORT    ?= 8000
ENGINE  ?= auto
ifeq ($(strip $(KANEVAS_SCRIPTS)),)
override KANEVAS_SCRIPTS := {{skill_scripts}}
endif
export KANEVAS_SCRIPTS
SCRIPTS ?= "$(KANEVAS_SCRIPTS)"
TOKENS  := "{{tokens}}"
RUN     := $(PY) $(SCRIPTS)/qgis_run.py run

.PHONY: check floors fetch prepare vendor style tiles glyphs web serve evidence

check:
	$(RUN) $(SCRIPTS)/datasources.py data-sources.yaml --tokens $(TOKENS) --check

floors:
	$(RUN) $(SCRIPTS)/check_floors.py data-sources.yaml $(if $(AFTER),--after $(AFTER))

fetch prepare:
	$(RUN) $(SCRIPTS)/run_steps.py data-sources.yaml $@ $(if $(LAYER),--layer $(LAYER))

vendor:
	bash vendor/fetch.sh

style:
	$(PY) $(SCRIPTS)/build_assets.py $(TOKENS) --out design/build --data-sources data-sources.yaml

tiles:
	$(RUN) build_tiles.py --data-sources data-sources.yaml --out tiles --engine $(ENGINE)

glyphs:
	$(RUN) build_glyphs.py --tokens $(TOKENS) --out glyphs $(if $(FONTS),--fonts $(FONTS))

web: vendor style tiles glyphs

serve:
	$(PY) serve.py $(PORT)

evidence:
	$(RUN) $(SCRIPTS)/web_evidence.py .
