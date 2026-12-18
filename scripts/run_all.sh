#!/usr/bin/env bash
# Run the whole measured experiment: 2 scenarios x 2 conditions x 2 agent orders = 8 sprints of 8 tasks.
# Usage: scripts/run_all.sh RESULTS_DIR [REP]   (needs MEKO_API_KEY; seeds one datapack per Meko sprint)
# A repeat reuses each sprint datapack: the knowledge base stays, the agents' memories and conversations
# are wiped first (`commonground forget`), so every Meko sprint starts with the standards and ADRs only.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?results dir}; REP=${2:-r1}
PY=${PYTHON:-.venv/bin/python}
mkdir -p "$OUT"
for scenario in merged lag; do
  for order in claude-first codex-first; do
    lagflag=""; [ "$scenario" = lag ] && lagflag="--lag"
    dp="cg-${scenario}-${order}"
    # the lifecycle demo promoted design decisions into this one's shared knowledge: repeats use a fresh datapack
    [ "$dp" = cg-merged-codex-first ] && [ "$REP" != r1 ] && dp="cg-merged-codex-first-2"
    [ -e "$OUT/$REP-$scenario-files-$order/results.json" ] || \
      $PY -m commonground sprint "$OUT/$REP-$scenario-files-$order" --condition files --order "$order" $lagflag
    if [ ! -e "$OUT/$REP-$scenario-meko-$order/results.json" ]; then
      $PY -m commonground seed "$dp" --description "Common Ground sprint datapack ($scenario, $order)"
      $PY -m commonground forget "$dp"
      $PY -m commonground sprint "$OUT/$REP-$scenario-meko-$order" --condition meko --order "$order" --datapack "$dp" $lagflag
    fi
  done
done
$PY -m commonground report "$OUT"/$REP-* > "$OUT/report-$REP.md"
echo "report: $OUT/report-$REP.md"
