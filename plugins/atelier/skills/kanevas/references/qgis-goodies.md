# QGIS goodies and work by hand

What a built project offers someone who works on it in QGIS, and how their work stays theirs. Menu paths are those of
the English UI of QGIS 4; they are **unchecked** until a user has clicked through them, so say so when you pass them on.

## Work by hand: `meine-<name>.qgz`

The build writes `<name>.qgz` from the data every time. Work by hand goes into `meine-<name>.qgz`:

1. The user copies `<name>.qgz` to `meine-<name>.qgz` once, beside it, and opens the copy. No script of this skill
   writes that file, and `build_project.py` refuses it as `--out`.
2. After a token change the project is rebuilt (`make stage2` or later); `meine-<name>.qgz` keeps its state. The user
   reloads what changed from `design/build/`:
   - layer styles: *Layer Properties ▸ Symbology ▸ Style ▸ Load Style…* → `design/build/styles/<id>.qml` (the
     greyscale twin is `<id>.greyscale.qml`); a print knockout comes along (below);
   - the symbol library: *Settings ▸ Style Manager ▸ Import/Export ▸ Import Item(s)…* → `design/build/qgis-symbols.xml`;
   - the token variables: *Project ▸ Properties ▸ Variables*, values from `design/build/project-variables.json`.
3. What the user changed in the token variables comes back with `tokens_diff.py` (below).

The tutorial of a print project walks this way step by step: `tutorial/06-by-hand.md`, made by `scaffold.py`.

## 1 · Token variables

Every colour and every width that comes from a token alias is a project variable: `tok_` plus the token path with `.`
and `-` as `_` (`role.map.water` → `tok_role_map_water`, `size.stroke.thin` → `tok_size_stroke_thin`). The styles carry
the static value and a data-defined override `var('tok_…')`, so:

- a value changed under *Project ▸ Properties ▸ Variables* changes the whole map at once;
- a style loaded into a project without the variable keeps its static value (the token's);
- the greyscale styles have fixed greys and no variables: they do not follow.

`design/build/project-variables.json` lists what the project should have (variable, token path, value, unit). The way
back:

```bash
python3 "$S/tokens_diff.py" meine-<name>.qgz --variables design/build/project-variables.json
```

prints one line per difference (`changed`, `missing`, `extra`) and the changed values as tailoring decisions in JSON
(`"decision": "adapt"`, `"by": "user"`, `from` and `to` both the token's own path, which imhof's `--check` accepts).
They are proposals: the user takes them to imhof, which writes them into `tokens.json`; nothing is taken over in silence.
`--check` exits 1 on any difference.

## 2 · Map themes and atlas

Every layer has two named styles, `default` and `greyscale`, and the project three map themes (the *Manage Map
Themes* button of the Layers panel):

| theme | shows |
|---|---|
| `print` | what the printer gets: unprinted paper stays unprinted; the ground only when `print.paper` says the paper is printed |
| `screen` | with the ground colour |
| `greyscale` | the greyscale styles (Rec. 709 luma of each colour), the ground as in print |

The layout's main map follows the theme `print`; switch the theme there and the map follows (the legend is made at
the build, from `print`). The inset has its own copies of the layers and follows no theme.

The theme `screen` shows the labels of print: the QGIS styles are made for paper, so they have the halo only when the
`media` of `role.text.halo` include `print`, and the print knockout. The halo of the screen is in the MapLibre style.

**Print knockout in `meine-<name>.qgz`:** a type role with `knockout: true` gets a label mask of 0.4 mm in the style of
the labelled layer, in both named styles. The mask names what it cuts by layer id and symbol-layer id: every data layer
has a fixed id (`<id>_` and a fixed suffix, the same in every build), every symbol layer a fixed id in its style. A copy
of the project has the same ids, so a style loaded again keeps the knockout. It is lost when the cut layer is removed and
added again (a new id), and a style loaded into another project finds nothing to cut: no knockout, no error. Then set it
by hand: *Layer Properties ▸ Labels ▸ Mask*, tick *Enable mask*, size 0.4 mm; then in the properties of each layer to cut,
*Masks*, tick the label mask for its line and pattern symbol layers, never for a solid fill.

**Atlas:** `make atlas` builds a series of sheets from one layout: a grid of sheets over the extent
(`stages/sheets.gpkg`, layer `sheets`, field `page`), overlapping by `OVERLAP_MM`, one PDF page per sheet with
`n / total`, the inset as an overview with the current sheet outlined, one legend for all sheets. The `atlas` template
has three layouts instead (`<product> overview`, `<product>`, `<product> index`); the sheets' layer also has the
neighbour pages `n_north`, `n_east`, `n_south`, `n_west` (empty at the edge), which a label in the layout can show
(`tutorial/04b-sheets-and-register.md`).

**Town plan:** the grid and the index are layout items of their own (`grid line x0`, `grid A top`, the index texts), not
QGIS's map grid; they are rebuilt with stage 4 and are fixed text in `meine-<name>.qgz` (a changed extent or cell size
needs the build). `tutorial/04b-grid-and-index.md` shows QGIS's own grid as the way by hand.

## 3 · The processing model

`models/prepare_layer.model3` is a QGIS processing model: reproject to `CRS`, clip to `EXTENT`, keep what `FILTER`
selects, simplify by `SIMPLIFY`. `make prepare` runs it headless through `qgis_process` in a throwaway profile, for every
layer whose `prepare` names it (`parameters` give `CRS` and `EXTENT`, never taken from `project`). In QGIS it opens in
the modeler (*Processing ▸ Graphical Modeler…* (new), then *Model ▸ Open Model…* (new)): the chain shows as boxes, and a
changed copy is saved under a new name in `models/` and named in the layer's `prepare.model`. A model of one's own needs a
parameter `INPUT` and exactly one output. Run it for the map with `make prepare LAYER=<id>`, which also checks the floor;
a run inside QGIS does not. The walk-through: `tutorial/07-models.md`.

## 4 · Loading the handover packages

`make handover` makes them (`workflow.md`, *8 · Handover*); here is how they arrive in QGIS:

- **`.qlr`:** *Layer ▸ Add Layer ▸ Add from Layer Definition File…* (new) → a file of `handover/layers/`. The group comes
  with its layers, both named styles and the data beside it. QGIS gives the layers new ids, so a print knockout does
  not come along: set it by hand (*Print knockout*, above).
- **Resource Sharing collection:** *Plugins ▸ Manage and Install Plugins…* (new), install *QGIS Resource Sharing*; in its
  window *Settings*, *Add repository* (new): the folder `handover/resource-sharing/` as a `file://` URL (`handover.md`
  names it); then install the collection under *All collections* (new). Its symbols land in the Style Manager, its models
  in the Processing Toolbox.
- **QField:** kanevas packs nothing; `handover/qfield/README.md` names what to fix first and leads to the skill
  feldbegehung (feld plugin), section 1 *Vorbereitung am Schreibtisch*: *Basiskarte offline und klein*, *Packen und auf
  dem Desktop öffnen*.

These menu paths are from `tutorial/08-handover.md` and unchecked like it.
