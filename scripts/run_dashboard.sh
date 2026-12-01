#!/usr/bin/env bash
# Launch the research dashboard on the most recent recorded run (or the run given as $1).
set -euo pipefail
cd "$(dirname "$0")/.."
RUN="${1:-$(ls -d results/mock/*/ results/live/*/ 2>/dev/null | tail -n 1)}"
exec streamlit run dashboard/app.py --theme.base dark --browser.gatherUsageStats false -- --run "${RUN%/}"
