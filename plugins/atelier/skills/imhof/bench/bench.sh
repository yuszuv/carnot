#!/usr/bin/env bash
# One headless benchmark run of the imhof skill with Claude Code.
#
#   bench/bench.sh [-p DIR] [-n neuruppin] [-m <model>] [-r <run-id>] [-- <extra claude flags>]
#
#   -p DIR    folder with the input photos; the files are copied, never moved. Without -p the folder is
#             $IMHOF_PHOTOS, else $IMHOF_PRUEFSTAND/<NAME>/photos (the private test bench; next to photos/
#             it may hold expected/ and runs/). Order: -p, then IMHOF_PHOTOS, then IMHOF_PRUEFSTAND.
#   -n NAME   benchmark name → evals/<NAME>-benchmark/benchmark.md (default: neuruppin)
#   -m MODEL  model for claude --model (default: Claude Code's default)
#   -r ID     run id (default: <date>-<nn>, next free number)
#   --        everything after it goes to claude unchanged
#
# The run starts in an empty folder under $IMHOF_BENCH_ROOT (default ${TMPDIR:-/tmp}/imhof-bench), so no
# project's CLAUDE.md, rules, hooks or .mcp.json colour it — only ~/.claude and the skill count.
# MODE is scripted (claude -p cannot ask), PUBLISH is no (claude -p publishes no artifacts).
# Afterwards one line is appended to $IMHOF_BENCH_ROOT/runs-<NAME>.tsv, never into the skill folder.
set -euo pipefail

skill_dir="$(cd "$(dirname "$0")/.." && pwd)"
name=neuruppin
photos="${IMHOF_PHOTOS:-}"
model=""
run=""
root="${IMHOF_BENCH_ROOT:-${TMPDIR:-/tmp}/imhof-bench}"

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while getopts "p:n:m:r:h" opt; do
  case "$opt" in
    p) photos="$OPTARG" ;;
    n) name="$OPTARG" ;;
    m) model="$OPTARG" ;;
    r) run="$OPTARG" ;;
    h) usage 0 ;;
    *) usage 1 ;;
  esac
done
shift $((OPTIND - 1))
[[ "${1:-}" == "--" ]] && shift

[[ -z "$photos" && -n "${IMHOF_PRUEFSTAND:-}" ]] && photos="$IMHOF_PRUEFSTAND/$name/photos"
if [[ -z "$photos" || ! -d "$photos" ]]; then
  echo "bench: no photo folder${photos:+ at $photos}; give it with -p, \$IMHOF_PHOTOS or \$IMHOF_PRUEFSTAND (<dir>/$name/photos)" >&2
  exit 2
fi
[[ -f "$skill_dir/evals/$name-benchmark/benchmark.md" ]] || { echo "bench: no evals/$name-benchmark/benchmark.md" >&2; exit 2; }
command -v claude >/dev/null || { echo "bench: claude not found" >&2; exit 2; }
command -v jq >/dev/null || { echo "bench: jq not found" >&2; exit 2; }

if [[ -z "$run" ]]; then
  n=1
  while [[ -e "$root/$(date +%F)-$(printf %02d "$n")" ]]; do n=$((n + 1)); done
  run="$(date +%F)-$(printf %02d "$n")"
fi
dir="$root/$run"
mkdir -p "$dir/photos"
find "$photos" -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.tif' -o -iname '*.tiff' \) \
  -exec cp {} "$dir/photos/" \;
count=$(find "$dir/photos" -type f | wc -l)
version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$skill_dir/../../.claude-plugin/plugin.json" 2>/dev/null || echo unversioned)

echo "bench: run $run · skill $version · $count photos · $dir"
cd "$dir"
start=$(date +%s)
status=0
claude -p "/imhof benchmark $name photos/ $run" \
  ${model:+--model "$model"} \
  --permission-mode acceptEdits \
  --allowedTools "Bash,Read,Write,Edit,Glob,Grep,Skill" \
  --permission-prompts none \
  --output-format json "$@" > claude-result.json || status=$?
minutes=$(( ($(date +%s) - start + 30) / 60 ))

report="work/$name-$run/run-report.json"
[[ -f "$report" ]] || report=/dev/null
row=$(jq -rn --arg run "$run" --arg version "$version" --arg model "${model:-default}" \
  --arg minutes "$minutes" --arg status "$status" \
  --slurpfile r <(cat "$report" 2>/dev/null || echo '{}') \
  --slurpfile c claude-result.json '
  ($r[0] // {}) as $r | ($c[0] // {}) as $c |
  [$run, $version, $model, $minutes, ($c.total_cost_usd // "" | tostring), $status,
   ($r.palette.paper.hex // ""), ($r.palette.violet.hex // ""),
   ($r.steps.stroke.chosen_system // ""), ($r.steps.type.chosen_system // ""),
   ($r.questions_asked // "" | tostring), ($r.decisions.by_assumption // "" | tostring),
   ($r.check.errors // "" | tostring), ($r.check.warnings // "" | tostring),
   (($r.deviations_from_skill // []) | length | tostring)] | @tsv')
log="$root/runs-$name.tsv"
[[ -f "$log" ]] || printf 'run\tskill\tmodel\tminutes\tcost_usd\texit\tpaper\tviolet\tstrokes\ttype\tquestions\tby_assumption\tcheck_errors\tcheck_warnings\tdeviations\n' > "$log"
printf '%s\n' "$row" >> "$log"

echo "bench: exit $status · $minutes min · report $dir/$report"
echo "bench: logged to $log"
exit "$status"
