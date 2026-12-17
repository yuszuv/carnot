# {{name}} ({{product}}, {{format}}, {{scale}}) — the steps of the map, from the folder of this file
#
#   make check          data-sources.yaml against the tokens (layers, classes, fields, floors given)
#   make floors         the feature counts of every layer against its floor (AFTER=fetch|prepare for one step)
#   make fetch          the `fetch` step of every layer of data-sources.yaml (LAYER=<id> for one), then its floor
#   make prepare        the `prepare` step the same way: shell text or the processing model models/prepare_layer.model3 (LAYER=<id> for one)
#   make frame          fit the map frame from points.csv (SHEET=297x210, the sheet in millimetres)
#   make stage1 … stage5  build the project up to that stage → stages/<n>.png and {{name}}.qgz
#   make sheet          stage 5: the layout and the export → export/{{name}}.pdf, export/{{name}}.png, export/export.log
#   make atlas          stage 5 as a series of sheets: one PDF page per sheet of a grid over the extent, "n / total" on each
#   make probe          stage 3 for one area only: make probe BBOX=xmin,ymin,xmax,ymax
#   make tutorial       the stage pictures into tutorial/img/, then the spots to fill and the unchecked chapters; PUBLIC=1:
#                       the pictures rendered again without the layers whose `use` is not any; CHECK=1: exit 1 while one is open
#
# The kanevas scripts are run with QGIS's Python (qgis_run.py finds it).
# KANEVAS_SCRIPTS=<scripts/ of the installed kanevas> when kanevas has moved (an update, another machine): see README.md.

PY      ?= python3
ifeq ($(strip $(KANEVAS_SCRIPTS)),)
override KANEVAS_SCRIPTS := {{skill_scripts}}
endif
export KANEVAS_SCRIPTS
SCRIPTS ?= "$(KANEVAS_SCRIPTS)"
TOKENS  := "{{tokens}}"
RUN     := $(PY) $(SCRIPTS)/qgis_run.py run

.PHONY: check floors fetch prepare frame stage1 stage2 stage3 stage4 stage5 sheet atlas probe tutorial

check:
	$(RUN) $(SCRIPTS)/datasources.py data-sources.yaml --tokens $(TOKENS) --check

floors:
	$(RUN) $(SCRIPTS)/check_floors.py data-sources.yaml $(if $(AFTER),--after $(AFTER))

fetch prepare:
	$(RUN) $(SCRIPTS)/run_steps.py data-sources.yaml $@ $(if $(LAYER),--layer $(LAYER))

frame:
	@test -n "$(SHEET)" || { echo "make frame: give the sheet in millimetres, e.g. SHEET=297x210" >&2; exit 1; }
	$(RUN) $(SCRIPTS)/frame_gate.py --points points.csv --scale {{scale}} --sheet $(SHEET) --out frame.json

stage1 stage2 stage3 stage4 stage5:
	$(PY) build_project.py --stage $(subst stage,,$@) --tokens $(TOKENS)

sheet: stage5

atlas:
	$(PY) build_project.py --stage 5 --tokens $(TOKENS) --atlas

probe:
	@test -n "$(BBOX)" || { echo "make probe: give the area, e.g. BBOX=401000,5801000,402000,5802000" >&2; exit 1; }
	$(PY) build_project.py --stage 3 --tokens $(TOKENS) --bbox $(BBOX)

tutorial:
	$(PY) $(SCRIPTS)/tutorial.py --project {{name}}.qgz$(if $(PUBLIC), --public)$(if $(CHECK), --check)
