> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 8 · Handing the map over

{{name}} can be handed over in three packages, each made with `make handover WHAT=<package>` into `handover/`. Make only
the one someone asked for. `make handover WHAT=<package> PUBLIC=1` makes a package for people outside the project: it leaves
out what `data-sources.yaml` marks with a `use` other than `any`, and its lines name what it left out.

## Layer definitions: `make handover WHAT=qlr`

One `.qlr` file per legend group, `handover/layers/<group>.qlr`, in the order of the legend; a layer whose class has no group
goes into `Other`. Each layer keeps its style. The data comes along as a copy under `handover/layers/data/`, with relative
paths, so the folder can move as a whole. With `PUBLIC=1` a layer with `use: private` or `use: non-commercial` is not
copied: a copy of the data is the data.

To use it in QGIS: *Layer ▸ Add from Layer Definition File…* (new) → a `.qlr` of `handover/layers/`.

## A style collection: `make handover WHAT=collection`

`handover/resource-sharing/` is a repository for the QGIS plugin *QGIS Resource Sharing*: one collection with the SVG
symbols, the symbol library, the layer styles, the processing models, preview pictures and a licence. It holds the style
only, never data; its preview pictures are rendered from the map without the layers whose `use` is not `any`, because a
collection is there to be shared. `handover/handover.md` says whether the style may be published: `publish: allowed`, `ask`
(the rights of the source or a font licence are unknown) or `no` (the source is protected).

To use it in QGIS:

1. *Plugins ▸ Manage and Install Plugins…* (new), install *QGIS Resource Sharing*.
2. *Plugins ▸ Resource Sharing ▸ Resource Sharing* (new), *Settings* (new), *Add repository* (new): the folder
   `handover/resource-sharing/` as a `file://` URL.
3. Under *All collections* (new) install the collection: its symbols land in the Style Manager, its models in the Processing
   Toolbox.

## The way to QField: `make handover WHAT=qfield`

kanevas does not pack for QField itself. It checks whether the project is ready: every SVG embedded in its style, every layer
path inside the project folder, and the fonts the device needs, as a list. Then it writes `handover/qfield/README.md`, which
leads on to the skill *feldbegehung* of the plugin *feld* (*Packen und Basiskarte*: QFieldSync, the cable, the base map).
