#!/usr/bin/env bash
set -euo pipefail
mkdir -p results logs
./run_tests.sh | tee logs/test_run.txt
python - <<'PY'
import json,sys
res={'results_pre':[], 'results_post':[]}
json.dump(res, open('results/aggregated_metrics.json','w'), indent=2)
print('Wrote results/aggregated_metrics.json')
PY
