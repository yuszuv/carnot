> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 1 · The data

Stage 1 of {{name}} reads `data-sources.yaml` and puts its layers into a new project: in drawing order, in the project CRS
{{crs}}, over the extent of the map. There are no styles yet: QGIS draws each layer in a colour of its own choosing.

![Stage 1: the layers of {{name}} in drawing order](img/stage-1.png)

<!-- fill: what this picture shows of {{name}}: the layers it draws, which of them lie on top, where the extent ends -->

## What the build makes, and why

- **The floors first.** Every layer names the least number of features its file holds after `fetch` and after `prepare`
  (`floor`). Stage 1 counts them and stops when one is short. A download that broke off halfway would otherwise be a map
  with a gap that nobody sees. `make floors` counts without building.
- **The layers in drawing order.** Areas at the bottom, lines over them, points on top, in the order of `data-sources.yaml`.
  Each layer gets a fixed id (`<id>_` and a fixed suffix), the same in every build, so a label mask can name it (chapter 3).
- **The CRS.** The project is in {{crs}}. A layer in another CRS is reprojected on the fly; where QGIS knows more than one
  way between the two, the build pins one and the log says `datum shift … pinned`, so every build draws the same.
- **The extent.** `frame.json` when there is one (`make frame` fits it to control points), else `project.extent` of
  `data-sources.yaml`. The picture shows exactly this extent; a town plan grows the extent of `data-sources.yaml` to fill
  its page first (`FILL_PAGE`, the town plan's chapter 4b).

## The same by hand in QGIS

In a new, empty project (never in `{{name}}.qgz`, which the next build writes again):

1. *Project ▸ Properties ▸ CRS* (new): choose {{crs}}.
2. *Layer ▸ Add Layer ▸ Add Vector Layer…* (new): the `file` of a layer, then its `layer`. Once per layer.
3. Drag the layers in the Layers panel into the order of `data-sources.yaml`, areas at the bottom.
4. Right-click a layer, *Show Feature Count* (new): the number beside its name is what the floor is compared with.
