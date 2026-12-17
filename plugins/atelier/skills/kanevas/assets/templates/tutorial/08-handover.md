> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 8 · Handing the map over

{{name}} can be handed over in three packages, each made with `make handover WHAT=<package>` into `handover/`. Make only
the one someone asked for. Each writes its lines into its section of `handover/handover.md` as well.

## Layer definitions: `make handover WHAT=qlr`

One `.qlr` file per legend group, `handover/layers/<group>.qlr` (`Land use` → `land-use.qlr`), in the order of the legend;
a layer whose class has no group goes into `Other`. Each file holds its group with the layers in the order the map draws
them, each with its two named styles, `default` and `greyscale`. The data comes along as a copy under
`handover/layers/data/`, one GeoPackage per layer, named by relative paths, so `handover/layers/` can move as a whole.

`make handover WHAT=qlr PUBLIC=1` is for people outside the project: it leaves out a layer whose `use` in
`data-sources.yaml` is `private` or `non-commercial`, its data included (a copy of the data is the data), and a line names
it: `left out: layer <id> (private): …`. Without `PUBLIC=1` a line names each file that holds such a layer.

To use it in QGIS: *Layer ▸ Add Layer ▸ Add from Layer Definition File…* (new) → a `.qlr` of `handover/layers/`.

QGIS gives every layer of a `.qlr` a new id when it loads it. When the map has a print knockout (labels freed from the
lines below them), its label masks name the layers they cut by id, so in a project made from these files they point
nowhere: no knockout, no error. Set it by hand there (*Layer Properties ▸ Labels ▸ Mask*; `handover.md` says so).

## A style collection: `make handover WHAT=collection`

`handover/resource-sharing/` is a repository for the QGIS plugin *QGIS Resource Sharing*: `metadata.ini` and one
collection under `collections/<slug>/` (the prefix of the tokens) with the SVG symbols (`svg/`), the symbol library
(`symbol/`), the layer styles (`style/`), the processing models (`models/`), a preview picture (`preview/map.png`) and a
`LICENSE`. It holds the style only, never data. The preview is rendered from the map as build stage 3 drew it, always
without the layers whose `use` is not `any`, because a collection is there to be shared (`PUBLIC=1` changes nothing here);
build stage 3 first.

`handover/handover.md` and the last line say whether the style may be published: `publish: allowed`, `ask` (the tokens
record no rights of the source the style came from, or the font licences are not confirmed) or `no` (the source is
protected). Check the licences of the fonts the styles name, then `make handover WHAT=collection FONTS_LICENSED=1`.
`AUTHOR="<name>"` writes the author into `metadata.ini`; without it the author is `unknown`.

To use it in QGIS:

1. *Plugins ▸ Manage and Install Plugins…* (new), install *QGIS Resource Sharing*.
2. *Plugins ▸ Resource Sharing ▸ Resource Sharing* (new), *Settings* (new), *Add repository* (new): the folder
   `handover/resource-sharing/` as a `file://` URL (`handover.md` names it).
3. Under *All collections* (new) install the collection: its symbols land in the Style Manager, its models in the Processing
   Toolbox.

## The way to QField: `make handover WHAT=qfield`

kanevas does not pack for QField itself. It reads the project file (no QGIS needed) and checks whether the project is ready,
one line per finding:

- `svg not embedded: <layer>/<file>`: a symbol names an SVG file instead of carrying it (`base64:`); a file on this computer
  is not on the device. Build stage 2 again.
- `path outside the project: <layer>`: the layer's file is named by an absolute path or lies above the project folder; QField
  takes the project folder as a whole.
- `fonts to install on the device: <list>`: the font families of the labels that are on (from stage 3 on) and of glyph symbols (a digit on a marker); the device has
  its own fonts, so install these there.

Findings are no error: the command still writes `handover/qfield/README.md`, which lists them, tells the way over the cable in
short (QFieldSync packs the project, the packed folder is copied to the device) and leads on to the skill *feldbegehung* of
the plugin *feld* (section 1 *Vorbereitung am Schreibtisch*: *Basiskarte offline und klein*, *Packen und auf dem Desktop öffnen*). The packing itself is done there.
