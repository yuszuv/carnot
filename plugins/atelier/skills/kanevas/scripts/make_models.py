#!/usr/bin/env python3
"""Build the processing models the skill ships: assets/models/prepare_layer.model3.

Needs: PyQGIS (QGIS's own Python; another Python runs the script again with QGIS's, when QGIS is found).

    make_models.py --out assets/models       writes prepare_layer.model3; exit 0, 3 without QGIS

    import make_models
    model = make_models.build_prepare_layer()    # a QgsProcessingModelAlgorithm (after qgis_run.start())

The model file is generated and checked in; tests/test_models.py rebuilds it and wants the same bytes. After a change here,
run `make_models.py --out assets/models` and check the file in.

prepare_layer prepares one vector layer for a map, in four steps:

    INPUT  → native:reprojectlayer (to CRS) → native:extractbyextent (EXTENT, clipped) → native:extractbyexpression (FILTER)
           → native:simplifygeometries (SIMPLIFY, distance in map units) → OUTPUT

Parameters: INPUT (vector layer), CRS, EXTENT (xmin,xmax,ymin,ymax [EPSG:…]), FILTER (expression, default true),
SIMPLIFY (tolerance ≥ 0 in units of CRS, default 0), and the output OUTPUT ("Prepared layer"). QGIS names a model's output
after its description, so qgis_process knows it as `prepared_layer`; run_steps.py asks qgis_process for that name and
fills INPUT and the output, data-sources.yaml gives the others under `parameters`.

For a Ruby reader: `QgsProcessingModelAlgorithm(...)` is `.new`; a tuple of tuples is a frozen Array of Arrays that the
`for … in` loop destructures like `each { |a, b| … }`; `main(argv)` returns the exit code.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402

if __name__ == "__main__":                       # first, before PyQGIS is imported: it may not be in this Python
    sys.stdout.reconfigure(encoding="utf-8")
    _code = qgis_run.rerun_with_qgis(__file__, sys.argv[1:])
    if _code is not None:
        sys.exit(_code)

PREPARE_LAYER = "prepare_layer"
GROUP = "kanevas"
COLUMN_X, PARAMETER_X, ROW = 400.0, 120.0, 110.0      # positions in the Model Designer: steps in a column, inputs left of them
DESCRIPTION = ("Prepares one vector layer for a map: reprojects it to CRS, clips it to EXTENT, keeps the features that "
               "match FILTER and simplifies the geometries by SIMPLIFY (map units of CRS; 0 keeps them). "
               "kanevas's run_steps.py fills INPUT and the output; data-sources.yaml gives the rest under prepare.parameters.")


def build_prepare_layer():
    """The model prepare_layer (see the module docstring) as a QgsProcessingModelAlgorithm. Needs a started QGIS."""
    from qgis.core import (Qgis, QgsProcessingModelAlgorithm, QgsProcessingModelChildAlgorithm,
                           QgsProcessingModelChildParameterSource, QgsProcessingModelOutput, QgsProcessingModelParameter,
                           QgsProcessingParameterCrs, QgsProcessingParameterExpression, QgsProcessingParameterExtent,
                           QgsProcessingParameterFeatureSource, QgsProcessingParameterNumber)
    from qgis.PyQt.QtCore import QPointF

    model = QgsProcessingModelAlgorithm(PREPARE_LAYER, GROUP)
    model.setHelpContent({"ALG_DESC": DESCRIPTION})
    parameters = (
        QgsProcessingParameterFeatureSource("INPUT", "Input layer", [Qgis.ProcessingSourceType.VectorAnyGeometry]),
        QgsProcessingParameterCrs("CRS", "Target CRS"),
        QgsProcessingParameterExtent("EXTENT", "Clip extent"),
        QgsProcessingParameterExpression("FILTER", "Keep features matching", "true", "INPUT"),
        QgsProcessingParameterNumber("SIMPLIFY", "Simplify tolerance (map units, 0 = keep)",
                                     Qgis.ProcessingNumberParameterType.Double, 0.0, False, 0.0),
    )
    for row, definition in enumerate(parameters):
        component = QgsProcessingModelParameter(definition.name())
        component.setPosition(QPointF(PARAMETER_X, ROW * (row + 1)))
        model.addModelParameter(definition, component)

    model_parameter = QgsProcessingModelChildParameterSource.fromModelParameter
    child_output = QgsProcessingModelChildParameterSource.fromChildOutput
    static = QgsProcessingModelChildParameterSource.fromStaticValue
    steps = (
        ("reproject", "native:reprojectlayer", {"INPUT": model_parameter("INPUT"), "TARGET_CRS": model_parameter("CRS")}),
        ("clip", "native:extractbyextent", {"INPUT": child_output("reproject", "OUTPUT"),
                                            "EXTENT": model_parameter("EXTENT"), "CLIP": static(True)}),
        ("filter", "native:extractbyexpression", {"INPUT": child_output("clip", "OUTPUT"),
                                                  "EXPRESSION": model_parameter("FILTER")}),
        ("simplify", "native:simplifygeometries", {"INPUT": child_output("filter", "OUTPUT"),
                                                   "METHOD": static(int(Qgis.VectorSimplificationAlgorithm.Distance)),
                                                   "TOLERANCE": model_parameter("SIMPLIFY")}),
    )
    for row, (child_id, algorithm, sources) in enumerate(steps):
        child = QgsProcessingModelChildAlgorithm(algorithm)
        child.setChildId(child_id)
        child.setDescription(child_id.capitalize())
        child.setPosition(QPointF(COLUMN_X, ROW * (row + 1)))
        for name, source in sources.items():
            child.addParameterSources(name, [source])
        model.addChildAlgorithm(child)
    output = QgsProcessingModelOutput("OUTPUT", "Prepared layer")
    output.setChildId("simplify")
    output.setChildOutputName("OUTPUT")
    output.setPosition(QPointF(COLUMN_X, ROW * (len(steps) + 1)))
    last = model.childAlgorithm("simplify")
    last.setModelOutputs({"OUTPUT": output})
    model.setChildAlgorithm(last)
    model.updateDestinationParameters()
    return model


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Build the processing models of kanevas (prepare_layer.model3).")
    parser.add_argument("--out", required=True, help="the folder to write prepare_layer.model3 into (assets/models)")
    args = parser.parse_args(argv)
    qgis_run.start()
    from qgis.analysis import QgsNativeAlgorithms
    from qgis.core import QgsApplication
    registry = QgsApplication.processingRegistry()
    if registry.providerById("native") is None:              # the steps need the native algorithms to name their outputs
        registry.addProvider(QgsNativeAlgorithms())
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{PREPARE_LAYER}.model3")
    if not build_prepare_layer().toFile(path):
        print(f"error: cannot write {path}")
        return 1
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
