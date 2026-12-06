# Benchmark run: neuruppin

Read this when a run starts with `benchmark neuruppin` — typed in a session with the six photos
attached, or started headless by `bench/bench.sh` with a photo folder. It replaces a long start
prompt: the run rules, the answer sheet and the report format live here, so every run gets the same
instructions and the start is one line.

## Settings from the start line

`benchmark neuruppin [photo-folder] [interactive] [publish] [run-id]`

| setting | default | from the start line |
|---|---|---|
| RUN_ID | today's date + a two-digit counter (`2026-12-05-01`), next free number in `work/` | a token like `2026-12-05-03` |
| PHOTOS | the attached files | a folder path (`photos/`) — use the image files in it |
| SKILL | `version` in `../../.claude-plugin/plugin.json` (relative to the skill folder), else `unversioned` | — |
| MODE | `scripted` | `interactive` |
| PUBLISH | `no` | `publish` |

Say the settings in the first sentence of the reply, then start. If there are not exactly six
photos, say so and stop (headless) or ask (interactive) — the run would not be comparable.

A headless run (`claude -p`, as `bench/bench.sh` starts it) cannot ask and cannot publish: MODE is
`scripted` and PUBLISH `no`, whatever the start line says. Paths below are relative to the folder
the run was started in.

## Rules

- Work only with these photos and the skill. Use no results, values or files from earlier
  conversations or runs, and do not read other conversations.
- Work folder: `work/neuruppin-<RUN_ID>/` with the skill's stage folders. Create nothing outside it.
- The photos are a protected work and not part of the skill (they come from the folder in the start line, e.g. your own `$IMHOF_PHOTOS`): never publish them, never trace them.
- MODE scripted: still ask every tailoring question, as a `QUESTION:` block with your
  recommendation; then answer it from the answer sheet below and carry on without pausing. What
  the sheet does not cover, decide by your recommendation and record as `"by": "assumption"`.
  MODE interactive: ask the user as the skill says.
- PUBLISH no: build the `project/` folder of the Design System artifact completely, but do not
  publish it. PUBLISH yes: publish it as a private artifact titled "Benchmark <RUN_ID> · Neuruppin".
- Write a timestamp (`date -Iseconds`) to the log before and after every stage.

## Answer sheet (MODE scripted only)

1. Purpose: a template for own town and farm maps in this style. Media: print A4 landscape and
   QGIS; web later, no screen sizes now.
2. Audience: visitors, lay people; reading size in print matters more than detail.
3. Extent and data: town centre, about 1 : 7 500; data from OSM and ALKIS Brandenburg.
4. Rights: reference board yes, but only in the private artifact, with a note in the README.
5. Steps: take the coherent system where it changes no step by more than 12 %, else rounded.
   Names as the skill proposes.
6. Colours: keep one ink in tint steps plus red only as a signal; add a green for parks and green
   space, derived from the existing logic (add). If a colour is demonstrably defined (the
   publisher's manual), adopt it with that evidence; a mere library match changes nothing.
7. Symbols: keep everything of the town plan; drop the overview inset (motorway, main railway,
   places).
8. Type: free fonts, as close as possible; sizes on a scale.
9. Additions: scale bar and source credit (add); no north arrow.

## Report (in addition to the skill's outputs)

- `work/neuruppin-<RUN_ID>/run-report.json` with exactly these keys:
  `run_id, skill, mode, started, finished, minutes_per_stage {0..7},
  photos {used, rejected, why}, registration {image: {inliers, error_px}},
  paper_mask {automatic: true|false, hex}, palette {name: {hex, oklch, status}},
  tints {name: percent}, steps {family: {chosen_system, values}}, casings_found,
  colour_standards {tone: verdict}, questions_asked (count),
  decisions {keep, adapt, drop, add, by_assumption}, check {errors, warnings},
  contrast_failures, artifact {components, published}, kickoff {open_slots, layers_in_data_sources},
  problems [text], deviations_from_skill [text]`
- `work/neuruppin-<RUN_ID>/run-report.md`: the same, readable, plus every `QUESTION:` block
  verbatim and an honest list of where you deviated from the skill or it let you down.
- Send the user both reports, `tokens.json`, `steps.md`, `reference-board.jpg` and the kickoff prompt.
  Write the reply to the user in German.
