---
type: llm
focus: trace
weight: 1
---

The street `Am Quellsee` has two features in the data (two line pieces, in the cells B3 and C3 of the fixture's extent) and stands in the index once, with both cells on its one entry: `Am Quellsee` followed by `B3, C3` (the cells the grid names for the extent the run used; two cells, one entry, not two entries and not one cell). Look at `export/<name>_2.png`: one line `Am Quellsee … B3, C3` (the cells may break onto a line of their own below the name), and the name nowhere else in the index. The build line counts it once: `index 7 names`. A name listed twice, or a name with only one of its two cells, fails.
