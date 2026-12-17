> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 2 · The styles

Stage 2 of {{name}} gives every layer the look of the tokens (`{{tokens}}`): its colours, widths and symbols, a ground
colour and three map themes. The labels stay off until stage 3, so this picture shows the symbols alone.

![Stage 2: the layers of {{name}} in the style of the tokens](img/stage-2.png)

<!-- fill: what this picture shows of {{name}}: which content classes it draws and how they tell apart, what falls into the else class -->

## What the build makes, and why

- **The assets.** `build_assets.py` writes `design/build/` from the tokens: the palette, the symbol library
  `qgis-symbols.xml`, the layer styles `styles/<id>.qml`, the project variables and the assets for MapLibre and Typst. Never
  edit them: they are made again from the tokens on every build.
- **The token variables.** Every colour and width that comes from a token is a project variable, `tok_` and the token path
  (`role.map.water` → `tok_role_map_water`). The styles read them, so one changed variable changes the whole map at once.
- **Two styles per layer.** `default` in colour and `greyscale` in the greys of those colours: a class that is told apart
  only by its hue shows up in the greyscale theme.
- **The classes.** Each feature falls into the content class `data-sources.yaml` gives its value. A value no class takes is
  drawn in the visible `else` class and counted in the log (`else: <n> feature(s) in <layer>`), never dropped.
- **The ground and the themes.** `print` is what the printer gets, `screen` has the ground colour, `greyscale` the grey
  styles. Unprinted paper stays unprinted: the ground is drawn in `print` only when the tokens say the paper is printed.

## The same by hand in QGIS

In `meine-{{name}}.qgz` (chapter 6):

1. A layer's style: *Layer Properties ▸ Symbology ▸ Style ▸ Load Style…* → `design/build/styles/<id>.qml`; the greyscale twin
   is `<id>.greyscale.qml`.
2. The symbols: *Settings ▸ Style Manager ▸ Import/Export ▸ Import Item(s)…* → `design/build/qgis-symbols.xml`.
3. The token variables: *Project ▸ Properties ▸ Variables*, the values from `design/build/project-variables.json`.
4. The themes: the *Manage Map Themes* button of the Layers panel; pick `print`, `screen` or `greyscale`.
5. One layer in grey: right-click it, *Styles ▸ greyscale* (new).
