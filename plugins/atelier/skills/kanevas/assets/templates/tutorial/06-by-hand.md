> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 6 · Work by hand

The build writes `{{name}}.qgz` from the data every time, so a change made there is gone after the next build. Work by hand
goes into a project of your own, `meine-{{name}}.qgz`. No script writes that file, and `build_project.py` refuses it.

## Your own project

1. Copy `{{name}}.qgz` to `meine-{{name}}.qgz` once, beside it, and open the copy.
2. After a change of the tokens the build runs again (`make stage2` or later); `meine-{{name}}.qgz` keeps its state.
3. Load into it what changed, from `design/build/`:
   - a layer's style: *Layer Properties ▸ Symbology ▸ Style ▸ Load Style…* → `design/build/styles/<id>.qml` (the greyscale
     twin is `<id>.greyscale.qml`);
   - the symbols: *Settings ▸ Style Manager ▸ Import/Export ▸ Import Item(s)…* → `design/build/qgis-symbols.xml`;
   - the token variables: *Project ▸ Properties ▸ Variables*, the values from `design/build/project-variables.json`.

## The print knockout

The label masks live in the styles and name what they cut by fixed ids (chapter 3). Your copy has the same ids, so a style
loaded again keeps its knockout. It is lost when the cut layer is removed and added again, since that gives it a new id. Then
set it by hand: *Layer Properties ▸ Labels ▸ Mask*, tick *Enable mask*, size 0.4 mm; then in the properties of each layer
to cut, *Masks*, tick the label mask for its line and pattern symbol layers, never for a solid fill.

## The way back

A token variable you changed under *Project ▸ Properties ▸ Variables* changes the whole map at once. To keep it, take it
back into the tokens:

```bash
python3 "{{skill_scripts}}/tokens_diff.py" meine-{{name}}.qgz --variables design/build/project-variables.json
```

It prints one line per difference (`changed`, `missing`, `extra`) and the changed values as proposals for imhof, which writes
them into the tokens. Nothing is taken over in silence; `--check` exits with 1 on any difference.
