> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 3 · The labels

Stage 3 of {{name}} turns on the labels the styles carry: the names of places, waters and streets in the type roles of the
tokens. Where the tokens ask for it, a label is knocked out of the lines beneath it in print.

![Stage 3: {{name}} with its labels](img/stage-3.png)

<!-- fill: what this picture shows of {{name}}: which names it writes, where a knockout or a halo keeps a name readable -->

## What the build makes, and why

- **Labels in the styles.** The labels are part of each layer's style, made from the typography tokens; stage 2 builds them
  and keeps them off, stage 3 turns them on in both styles of the layer. A map can thus be checked without its names first.
- **The halo by medium.** The QGIS styles are made for paper. A label has a halo there only when the `media` of the token
  `role.text.halo` include `print`; the halo of the screen is in the MapLibre style. The theme `screen` therefore shows the
  labels of print.
- **The print knockout.** A type role with `knockout: true` cuts its labels out of the lines beneath them instead of drawing
  a halo: a mask of 0.4 mm around the letters. It cuts the line and pattern symbol layers of the other layers, never a solid
  fill (a hole in a wood would look like a white halo) and never the layer of the label itself (a river keeps its line under
  its own name). The log counts the layers: `knockout: <n> layer(s)`.
- **The masks travel with the style.** The mask names what it cuts by layer id and symbol-layer id, and both are fixed: the
  same in every build and in a copy of the project. A style loaded again into `meine-{{name}}.qgz` keeps its knockout; in a
  project of other origin the mask finds nothing to cut, so there is no knockout and no error.

## The same by hand in QGIS

In `meine-{{name}}.qgz`:

1. Labels of a layer: *Layer Properties ▸ Labels*, *Single Labels* (new), the field with the names.
2. A knockout that got lost (the cut layer was removed and added again, which gives it a new id):
   *Layer Properties ▸ Labels ▸ Mask*, tick *Enable mask*, size 0.4 mm.
3. Then, in the properties of each layer to cut, *Masks*: tick the label mask for its line and pattern symbol layers, never for
   a solid fill.
