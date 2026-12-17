# kanevas — local workflow (run from the skill folder)
#
#   make test          unit tests (a few minutes with QGIS)
#   make e2e           end to end: make_fixture → scaffold → build_project --stage 1 … 5 of the mini project in /tmp, also as a
#                      town plan and as an atlas (skips without QGIS); the web map's evidence with Chromium (fetches the
#                      pinned viewer libraries with make vendor; skips without Chromium or network)
#   make env           what this machine has: QGIS, GDAL, optional tools; TOKENS=design/tokens.json also checks fonts
#   make package       dist/$(SKILL).skill — the zip for the Claude app
#   make clean         remove dist/ and __pycache__
#
# QGIS brings its own Python, so there is no venv target and no pip install.
# Nothing here writes into the skill folder except dist/ (make package).

SKILL   ?= kanevas
PY      ?= python3
PLUGIN_JSON ?= ../../.claude-plugin/plugin.json
VERSION := $(shell python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' $(PLUGIN_JSON) 2>/dev/null || echo unversioned)

export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test e2e env package clean

test:
	$(PY) -m unittest discover -s tests
	if [ -f ../../../../tests/test_shared_copies.py ]; then $(PY) ../../../../tests/test_shared_copies.py; fi

e2e:
	KANEVAS_E2E=1 $(PY) -m unittest -v tests.test_e2e tests.test_town_plan tests.test_atlas_template tests.test_web_evidence

env:
	$(PY) scripts/qgis_run.py env $(if $(TOKENS),--tokens $(TOKENS))

package:
	@command -v zip >/dev/null || { echo "make package: zip not found" >&2; exit 1; }
	@rm -rf dist && mkdir -p dist/$(SKILL)
	@find . \( -name .git -o -name dist -o -name __pycache__ \) -prune -o ! -type d \
		! \( -name '*.pyc' -o -name .DS_Store -o -name '*~' -o -name '*.swp' \) \
		-print0 | tar --null -T - -cf - | tar -xf - -C dist/$(SKILL)
	@chmod -R u+w dist
	@cd dist && zip -qr $(SKILL).skill $(SKILL) && rm -rf $(SKILL)
	@echo "→ dist/$(SKILL).skill ($(VERSION))"

clean:
	rm -rf dist
	find . -name __pycache__ -prune -exec rm -rf {} +
