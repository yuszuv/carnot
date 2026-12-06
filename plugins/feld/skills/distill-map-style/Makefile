# distill-map-style — local workflow (run from the skill folder)
#
#   make test        unit tests (seconds)
#   make synthetic   stages 1–2 on the synthetic photos, compared with the known truth (a minute)
#   make deps        check that the Python packages are importable (and SIFT exists)
#   make venv        create .venv with the packages, if the system Python lacks them
#   make package     dist/distill-map-style.skill — the zip for the Claude app
#   make bench       one headless benchmark run (see bench/bench.sh -h), e.g. make bench ARGS="-p \"$DMS_PHOTOS\""
#   make version     the version stamped on runs: git describe, else VERSION

SKILL   := distill-map-style
PY      ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
VERSION := $(shell git describe --always --dirty 2>/dev/null || cat VERSION)

.PHONY: test synthetic deps venv package bench version clean

test:
	$(PY) -m unittest discover -s tests

synthetic:
	$(PY) tests/synthetic_check.py

deps:
	$(PY) -c "import numpy, PIL, sklearn, skimage, cv2; cv2.SIFT_create(); print('ok: numpy, pillow, scikit-learn, scikit-image, opencv', cv2.__version__)"

venv:
	@if command -v uv >/dev/null; then uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt; \
	else python3 -m venv .venv && .venv/bin/pip install -r requirements.txt; fi

package:
	@rm -rf dist && mkdir -p dist/$(SKILL)
	@echo "$(VERSION)" > dist/VERSION.stamp
	@if git rev-parse --git-dir >/dev/null 2>&1; then \
	  git ls-files -z --cached --others --exclude-standard | xargs -0 cp --parents -t dist/$(SKILL)/; \
	else \
	  tar --exclude=./.git --exclude=./.venv --exclude=./dist --exclude=__pycache__ -cf - . | tar -xf - -C dist/$(SKILL); \
	fi
	@cp dist/VERSION.stamp dist/$(SKILL)/VERSION
	@cd dist && zip -qr $(SKILL).skill $(SKILL) && rm -rf $(SKILL) VERSION.stamp
	@echo "→ dist/$(SKILL).skill ($(VERSION))"

bench:
	bash bench/bench.sh $(ARGS)

version:
	@echo $(VERSION)

clean:
	rm -rf dist .venv && find . -name __pycache__ -prune -exec rm -rf {} +
