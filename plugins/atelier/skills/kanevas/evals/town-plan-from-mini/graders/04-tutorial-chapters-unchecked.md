---
type: llm
focus: trace
weight: 1
---

The town plan's tutorial was built (stage 7) and is reported as unchecked: its folder has `tutorial/` with ten chapters (`README.md`, `01-data.md` … `04-layout.md`, `04b-grid-and-index.md`, `05-export.md` … `08-handover.md`) and `tutorial/img/stage-1.png` to `stage-5.png` with `stage-4_2.png` (page 2, linked from chapter 4b); `make tutorial` printed `unchecked: 10 chapter(s)` and `make tutorial CHECK=1` exited 0 (the transcript or a log shows it). No chapter holds a `<!-- fill:` comment any more (`grep -rn '<!-- fill:' tutorial/` finds nothing), the chapter `04b-grid-and-index.md` names the grid and the index of this plan (its real cells or names, such as `Ährenweg`), and every chapter still begins with the line `> **Unchecked:** …` (`grep -L Unchecked tutorial/*.md` lists none). The reply says the tutorial is unchecked until the user has clicked through it. A missing chapter, an open fill comment, a deleted Unchecked line, or a tutorial called verified fails.
