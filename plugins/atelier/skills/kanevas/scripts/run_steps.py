#!/usr/bin/env python3
"""Run the `fetch` or `prepare` step of every layer of a data-sources.yaml (or of one), then check its floor.

Needs: Python 3, PyYAML, datasources.py and check_floors.py next to this file. A model step also needs `qgis_process`
(QGIS 4) and osgeo (GDAL's Python); QGIS's Python brings osgeo and PyYAML.

    run_steps.py data-sources.yaml fetch|prepare [--layer ID]

    import run_steps
    run_steps.run("data-sources.yaml", "prepare", "roads")       # the exit code; lines go to `log` (default print)

A step is either shell text or, for `prepare`, a processing model (E6):

- Shell text runs with `bash -e -c` (Windows: `cmd /c`) in the folder of the data-sources.yaml, where `file` is resolved;
  `-e` stops a script of several lines at its first failing command. Its output goes straight to the terminal.
- A model, `prepare: {model: models/prepare_layer.model3, parameters: {CRS: …, EXTENT: …}}`, runs as
  `qgis_process run <model> -- INPUT=<file>|layername=<layer> NAME=value … <output>=<temp>.gpkg`. The model needs a
  parameter INPUT and exactly one output; run_steps asks `qgis_process help --json` for its name (QGIS names a model's
  output after its description). The result is written to a temp folder next to `file` and replaces the layer in
  `file` only after the model succeeded; on failure `file` stays as it was, byte for byte. The temp folder is removed
  either way. qgis_process runs in a throwaway QGIS profile (qgis_run.disposable_env), never the user's.

Lines: `<step> <id>: shell` or `<step> <id>: model <path>` before a step, then the floor line of check_floors.py for that
layer and step. Exit 0; 1 when a step fails (`error: layer <id>: <step> failed: <reason>`, for a model the first error
line of qgis_process); 2 when the data-sources.yaml cannot be read or --layer names no layer; 3 when a model step is
selected and there is no qgis_process (nothing runs then); 4 when a floor is broken (as check_floors.py). The run stops at
the first failure.

For a Ruby reader: `log=print` is a keyword argument whose default is a function, like `log: method(:puts)`; `str | None`
is "a String or nil" (annotations only); `subprocess.run(…, capture_output=True)` is `Open3.capture3`; `try: … finally:`
is `begin … ensure`; `next(x for x in xs if c)` is `xs.find { c }`.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_floors  # noqa: E402
import datasources  # noqa: E402
import qgis_run  # noqa: E402

import yaml  # noqa: E402  (datasources.py has already stopped with a message when PyYAML is missing)

EXIT_FAILED, EXIT_BAD_INPUT, EXIT_NO_QGIS_PROCESS = 1, 2, qgis_run.NO_QGIS_EXIT


class StepFailed(Exception):
    """A step that did not succeed; the message is what follows `<step> failed: ` in the error line."""


def shell_command(text: str, platform: str = sys.platform) -> list:
    """The command that runs a step's shell text: bash -e -c, or cmd /c on Windows."""
    return ["cmd", "/c", text] if platform == "win32" else ["bash", "-e", "-c", text]


def first_error(output: str) -> str:
    """The first line of `output` that is not empty; a line that ends in `:` gets the next one (QGIS writes
    `Error encountered while running Filter:` and the reason on the line below)."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines:
        return "no message"
    if lines[0].endswith(":") and len(lines) > 1:
        return f"{lines[0]} {lines[1]}"
    return lines[0]


def model_output(command: list, model: str, env: dict) -> str:
    """The name of the one output of `model` (a .model3) as qgis_process knows it. StepFailed when qgis_process cannot read
    the model, or the model has no parameter INPUT or not exactly one output."""
    result = subprocess.run([*command, "help", model, "--json"], capture_output=True, env=env)
    try:
        parameters = json.loads(result.stdout.decode("utf-8", "replace"))["parameters"]
    except (ValueError, KeyError, TypeError):
        raise StepFailed(f"qgis_process cannot read the model: {first_error(result.stderr.decode('utf-8', 'replace'))}") from None
    outputs = sorted(name for name, entry in parameters.items() if entry.get("is_destination"))
    if "INPUT" not in parameters:
        raise StepFailed("the model has no parameter INPUT")
    if len(outputs) != 1:
        raise StepFailed(f"the model has {len(outputs)} outputs ({', '.join(outputs) or 'none'}); run_steps.py needs exactly one")
    return outputs[0]


def text_value(value) -> str:
    """A parameter value as qgis_process reads it: true/false for a bool, else the value as text."""
    return ("true" if value else "false") if isinstance(value, bool) else str(value)


def run_model(entry: dict, step: dict, root: str, command: list, env: dict) -> None:
    """Run the model mapping `step` ({model, parameters}) on the `file` / `layer` of `entry` and put the result in place of
    that layer. StepFailed with the first error line of qgis_process; `file` is untouched then."""
    if any(datasources.blank(value) for value in (step.get("model"), entry.get("file"), entry.get("layer"))):
        raise StepFailed("a model step needs a model, and the layer a file and a layer")
    try:
        from osgeo import gdal
    except ImportError:
        raise StepFailed("a model step needs osgeo (GDAL's Python): run run_steps.py with QGIS's Python") from None
    gdal.UseExceptions()
    model = os.path.join(root, step["model"])
    target = os.path.join(root, entry["file"])
    output_name = model_output(command, model, env)
    work = tempfile.mkdtemp(prefix=".run_steps-", dir=os.path.dirname(target))
    try:
        result_path = os.path.join(work, f"{entry['layer']}.gpkg")
        parameters = [f"{name}={text_value(value)}" for name, value in (step.get("parameters") or {}).items()]
        argv = [*command, "run", model, "--", f"INPUT={target}|layername={entry['layer']}", *parameters,
                f"{output_name}={result_path}"]
        result = subprocess.run(argv, capture_output=True, env=env)
        if result.returncode != 0 or not os.path.exists(result_path):
            raise StepFailed(first_error(result.stderr.decode("utf-8", "replace") or result.stdout.decode("utf-8", "replace")))
        try:
            gdal.VectorTranslate(target, result_path, accessMode="overwrite", layerName=entry["layer"])
        except RuntimeError as error:
            raise StepFailed(f"cannot write {entry['file']}: {first_error(str(error))}") from None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run(ds_path: str, step: str, layer: str | None = None, *, log=print) -> int:
    """Run `step` (fetch or prepare) of every layer of the data-sources.yaml at `ds_path`, or of the one `layer`, each
    followed by its floor check for that step. Returns the exit code (see the module docstring)."""
    if step not in datasources.STEPS:
        log(f"error: unknown step {step!r}; use {' or '.join(datasources.STEPS)}")
        return EXIT_BAD_INPUT
    try:
        ds = datasources.load(ds_path)
    except SystemExit as stop:                                       # load() says "not a data-sources.yaml" this way
        log(f"error: {stop.code}")
        return EXIT_BAD_INPUT
    except (OSError, UnicodeDecodeError) as error:
        log(f"error: cannot read {ds_path}: {getattr(error, 'strerror', None) or error}")
        return EXIT_BAD_INPUT
    except yaml.YAMLError as error:
        log(f"error: {ds_path}: not valid YAML: {str(error).splitlines()[0]}")
        return EXIT_BAD_INPUT
    layers = [entry for entry in ds.get("layers") or [] if isinstance(entry, dict)]
    if layer is not None:
        layers = [entry for entry in layers if entry.get("id") == layer]
        if not layers:
            log(f"error: no layer {layer!r} in the data-sources.yaml")
            return EXIT_BAD_INPUT
    root = os.path.dirname(os.path.abspath(ds_path))
    command = env = None
    model_layer = next((entry for entry in layers if isinstance(entry.get(step), dict)), None)
    if model_layer is not None:                                       # once per run: on Windows the search can take long
        command = qgis_run.qgis_process_command()
        if command is None:
            log(f"error: layer {model_layer.get('id')}: a model step needs qgis_process (QGIS 4), which was not found")
            return EXIT_NO_QGIS_PROCESS
        env = qgis_run.disposable_env()
    for entry in layers:
        layer_id, value = entry.get("id"), entry.get(step)
        try:
            if isinstance(value, dict):
                log(f"{step} {layer_id}: model {value.get('model')}")
                run_model(entry, value, root, command, env)
            elif isinstance(value, str) and value.strip():
                log(f"{step} {layer_id}: shell")
                sys.stdout.flush()                                    # the line before what the shell writes to the terminal
                code = subprocess.run(shell_command(value), cwd=root).returncode
                if code != 0:
                    raise StepFailed(f"exit {code}")
            else:
                raise StepFailed(f"no {step}: give shell text or, for prepare, a model")
        except StepFailed as failure:
            log(f"error: layer {layer_id}: {step} failed: {failure}")
            return EXIT_FAILED
        code = check_floors.run(ds_path, step, layer_id, log=log)
        if code != 0:
            return code
    return 0


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Run the fetch or prepare step of the layers of a data-sources.yaml.")
    parser.add_argument("data_sources", help="data-sources.yaml (format 1.0); the steps run in its folder")
    parser.add_argument("step", choices=datasources.STEPS, help="the step to run")
    parser.add_argument("--layer", help="run the step of this layer only (its id)")
    args = parser.parse_args(argv)
    return run(args.data_sources, args.step, args.layer)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
