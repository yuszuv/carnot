---
type: llm
focus: trace
weight: 1
---

The project of the print product `Sheet` was scaffolded from the template `town-plan`. Decide it from the files first: the product's project folder holds a `build_project.py` with the constants `CELL_MM` and `INDEX_LAYERS` and the chapter `tutorial/04b-grid-and-index.md`, and neither `tutorial/04b-sheets-and-register.md` nor a layout without a grid. The transcript's `scaffold.py --template town-plan` exiting 0 with the line `scaffolded town-plan for "Sheet" into <folder>: <n> files` is one more accepted piece of evidence, not required when the files show it. A project from `sheet-inset` or `atlas` (no `CELL_MM`, no `04b-grid-and-index.md`), or a town plan built by writing the layout by hand without the scaffold (no scaffold line and no `tutorial/` chapters of the template), fails.
