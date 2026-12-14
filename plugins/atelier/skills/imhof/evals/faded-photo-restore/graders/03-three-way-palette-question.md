---
type: llm
focus: trace
weight: 1
---

The palette round is asked as one QUESTION: block with the three options measured, restored and stronger, per tone or bundled, with a recommendation that follows recommend_restored (restored when it holds, else measured with the recommend_reason); the decisions in tailoring match the answer taken: restored is an alias `{restored.palette.x}` kept from source.palette.x, stronger is adapt with the reason "stronger than the original", measured is keep, all with `by: assumption`.
