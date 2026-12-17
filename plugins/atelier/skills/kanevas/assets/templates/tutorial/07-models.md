> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 7 · The processing model

The `prepare` step of a layer is shell text or a processing model. {{name}} has the model `models/prepare_layer.model3`: it
reprojects a layer to `CRS`, clips it to `EXTENT`, keeps what `FILTER` selects and simplifies it by `SIMPLIFY`. A model is
a chain of QGIS tools you can see, change and run in QGIS itself, without a line of shell.

<!-- fill: which layers of {{name}} run a model in prepare, with which parameters; or that every prepare step is shell text -->

## How a layer uses it

```yaml
    prepare:
      model: models/prepare_layer.model3
      parameters:
        CRS: EPSG:25833
        EXTENT: 400000,406000,5800000,5804000 [EPSG:25833]
        FILTER: '"kind" = ''track'''      # optional, default true
        SIMPLIFY: 0                       # optional, in map units, default 0
```

`CRS` and `EXTENT` are not taken from `project` of `data-sources.yaml`: every layer that runs the model names them under
`parameters`. `make prepare` runs the `prepare` step of every layer, `make prepare LAYER=<id>` of one. A model runs through
`qgis_process`, the command-line tool of QGIS, in a throwaway profile, so your own QGIS settings are never touched. The result
replaces the layer in `file` only when the model succeeded; a failed model leaves the file as it was and names the layer and
the first error line. Then the floor of `prepare` is checked.

## The contract of a model

`make prepare` gives the model the layer as the parameter `INPUT` and takes its one output. A model of your own keeps this:

- a vector layer parameter named `INPUT`;
- exactly one output. QGIS names it after its description (`prepared_layer` in this model); `make prepare` asks the model
  for its one output, so the name is yours to choose, but a second output is refused;
- any other parameter is named under `parameters` in capitals (`FILTER`, `SIMPLIFY`).

## The same by hand in QGIS

1. *Processing ▸ Graphical Modeler…* (new) opens the Model Designer.
2. In it, *Model ▸ Open Model…* (new) → `models/prepare_layer.model3`. The chain shows as boxes: input, reproject, clip,
   filter, simplify, output.
3. Change it, for example add a tool from the *Algorithms* (new) panel between the filter and the output and connect it,
   then *Model ▸ Save Model As…* (new) under a new name in `models/`. Point the layer's `prepare.model` at the new file.
4. To try it on one layer: *Model ▸ Run Model…* (new). For the map, run `make prepare LAYER=<id>`: only that run checks the
   floor and keeps the file as it was when the model fails.
