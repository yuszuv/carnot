# imhof — local workflow (run from the skill folder)
#
#   make test          unit tests (seconds)
#   make synthetic     stages 1–2 on the synthetic photos and their glare and faded variants, compared with the known truth (about 40 seconds)
#   make deps          check numpy and Pillow (all that vector and data sources need)
#   make deps-images   check OpenCV (with SIFT), scikit-learn and scikit-image (photo and scan stages)
#   make deps-vector   check pdfplumber (only read_vector.py on a PDF; SVG needs nothing extra)
#   make venv          create a virtualenv with the packages in $(VENV), if the system Python lacks them
#   make package       dist/$(SKILL).skill — the zip for the Claude app (photos outside evals/*/files/ stay out)
#   make bench         one headless benchmark run (see bench/bench.sh -h), e.g. make bench ARGS="-p \"$IMHOF_PHOTOS\""
#   make version       the version stamped on runs: "version" in ../../.claude-plugin/plugin.json, else unversioned
#   make clean         remove dist/ and __pycache__
#
# Nothing here writes into the skill folder except dist/ (make package). The folder may be read-only
# in a plugin cache, so the virtualenv lives under the cache directory instead.

SKILL   ?= imhof
VENV    ?= $(or $(XDG_CACHE_HOME),$(HOME)/.cache)/$(SKILL)/venv
PY      ?= $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,python3)
PLUGIN_JSON ?= ../../.claude-plugin/plugin.json
VERSION := $(shell python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' $(PLUGIN_JSON) 2>/dev/null || echo unversioned)

export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test synthetic deps deps-images deps-vector venv package bench version clean

test:
	$(PY) -m unittest discover -s tests
	if [ -f ../../../../tests/test_shared_copies.py ]; then $(PY) ../../../../tests/test_shared_copies.py; fi

synthetic:
	$(PY) tests/synthetic_check.py

deps:
	$(PY) -c "import numpy, PIL; print('ok: numpy', numpy.__version__, '· pillow', PIL.__version__)"

deps-images:
	$(PY) -c "import cv2, sklearn, skimage; cv2.SIFT_create(); print('ok: opencv', cv2.__version__, '(SIFT) · scikit-learn', sklearn.__version__, '· scikit-image', skimage.__version__)"

deps-vector:
	$(PY) -c "import pdfplumber; print('ok: pdfplumber', pdfplumber.__version__)"

venv:
	@mkdir -p "$(dir $(VENV))"
	@if command -v uv >/dev/null; then uv venv "$(VENV)" && uv pip install --python "$(VENV)/bin/python" -r requirements.txt; \
	else python3 -m venv "$(VENV)" && "$(VENV)/bin/pip" install -r requirements.txt; fi
	@echo "→ $(VENV)/bin/python"

package:
	@command -v zip >/dev/null || { echo "make package: zip not found" >&2; exit 1; }
	@rm -rf dist && mkdir -p dist/$(SKILL)
	@find . \( -name .git -o -name .venv -o -name dist -o -name __pycache__ \) -prune -o ! -type d \
		! \( -name '*.pyc' -o -name runs.tsv -o -name .DS_Store -o -name '*~' -o -name '*.swp' \) \
		! \( \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.heic' \) ! -path './evals/*/files/*' \) \
		-print0 | tar --null -T - -cf - | tar -xf - -C dist/$(SKILL)
	@chmod -R u+w dist
	@cd dist && zip -qr $(SKILL).skill $(SKILL) && rm -rf $(SKILL)
	@echo "→ dist/$(SKILL).skill ($(VERSION))"

bench:
	bash bench/bench.sh $(ARGS)

version:
	@echo $(VERSION)

clean:
	rm -rf dist
	find . -name __pycache__ -prune -exec rm -rf {} +
