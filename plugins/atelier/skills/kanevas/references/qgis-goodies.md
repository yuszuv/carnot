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
`n / total`, the inset as an overview with the current sheet outlined, one legend for all sheets.

## 3 · Processing models and 4 · handover packages (0.11)

Not in this version: data preparation as `.model3` (visible in the Graphical Modeler, headless through
`qgis_process`), `.qlr` per layer group, a style collection for the QGIS Resource Sharing plugin, and a QField
package (through feldbegehung). Name them as open when the user asks.
