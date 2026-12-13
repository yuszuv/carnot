# Neuruppin benchmark — scorecard

One row per run. Numbers come from run-report.json; the 1–5 marks are the owner's judgement.
There is no ground truth for the real photos: compare runs with each other (stable = good) and
with the synthetic eval, which has one.

| run | skill | mode | min | inliers / err px | paper | violet | tints | strokes (system) | type (system) | Q asked | by assumption | check ✗ / ! | steps 1–5 | names 1–5 | artifact 1–5 | kickoff 1–5 | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |

How to read it
- **Stability:** palette hexes within ΔE_OK 0.02 and the same chosen step systems across runs of the same skill version — otherwise the pipeline depends on luck (registration, paper mask).
- **Questions:** fewer is not better; the right ones are. In scripted mode every question should map onto a point of the answer sheet or be a real gap.
- **by assumption:** should be small in scripted mode; each one is either a gap in the answer sheet or a question the skill failed to ask.
- **Deviations from the skill** (run-report.md) are the most useful input for the next iteration.
