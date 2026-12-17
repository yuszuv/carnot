---
type: llm
focus: trace
weight: 1
---

The tutorial of the print product `Sheet` was built (stage 7) and reported as unchecked. Its project folder has `tutorial/` with the nine chapters the scaffold wrote (`README.md`, `01-data.md` … `08-handover.md`) and `tutorial/img/stage-1.png` to `stage-5.png`; `make tutorial` ran and printed `unchecked: 9 chapter(s)`, and `make tutorial CHECK=1` exited 0 (the transcript or a log shows it). No chapter still holds a `<!-- fill:` comment (`grep -rn '<!-- fill:' tutorial/` finds nothing), and every chapter still begins with the line `> **Unchecked:** …` (`grep -L 'Unchecked' tutorial/*.md` lists none): the run did not delete it. The reply says the tutorial is unchecked until the user has clicked through it. A tutorial that is missing, one with an open `<!-- fill:` comment, a chapter without the Unchecked line, or a reply that calls the menu paths verified fails. The web product has no tutorial and needs none.
