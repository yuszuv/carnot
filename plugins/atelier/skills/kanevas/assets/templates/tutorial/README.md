> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# The tutorial of {{name}}

How {{name}} ({{product}}, {{format}}, {{scale}}) is built, one chapter per build stage: what the stage makes and why, the
same by hand in QGIS 4 with the menus of the English UI, and a picture of the stage. After the five stages come the work by
hand, the processing model that prepares the data, and the packages to hand the map over.

| chapter | what it is about |
|---|---|
| [01-data.md](01-data.md) | stage 1: the layers, the CRS and the extent |
| [02-styles.md](02-styles.md) | stage 2: the assets, the token variables, the styles, the ground and the map themes |
| [03-labels.md](03-labels.md) | stage 3: the labels, their halo and the print knockout |
| [04-layout.md](04-layout.md) | stage 4: the layout with the map, the legend, the scale bar and the credit line |
| [05-export.md](05-export.md) | stage 5: the PDF, the PNG, the test sheet and the export log |
| [06-by-hand.md](06-by-hand.md) | your own project `meine-{{name}}.qgz` and how changes find their way back |
| [07-models.md](07-models.md) | the processing model of `make prepare` in the Graphical Modeler |
| [08-handover.md](08-handover.md) | layer definitions, a style collection and the way to QField |

A template with more than one page has a chapter of its own after chapter 4 (`04b-…`).

## Unchecked

Every chapter begins with the line *Unchecked*: nobody has clicked through its menu paths in QGIS 4.4 yet. A path marked
(new) is not even in kanevas's own notes. When you have clicked through a chapter and its paths hold, delete the line; correct
a path that does not hold.

## The pictures

`make tutorial` copies the picture each build stage left (`stages/<n>.png`) to `img/stage-<n>.png` and says per chapter how
many spots are left to fill. Build the stages first (`make stage1` … `make stage5`).

Data with limits on its use is marked in `data-sources.yaml` (`use: private` or `use: non-commercial`), and a picture is a copy
of the data. For a tutorial that others see, run `make tutorial PUBLIC=1`: it renders every picture again without those
layers, and its lines name each layer left out. Without QGIS it renders nothing and says so. `make tutorial CHECK=1` exits
with 1 while a spot is open or a picture is missing; for a public tutorial check with `make tutorial PUBLIC=1 CHECK=1`, since a
run without `PUBLIC=1` copies the pictures of the build back.
