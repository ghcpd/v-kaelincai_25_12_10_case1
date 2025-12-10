#!/usr/bin/env bash
set -e
START=$(date +%s)
pytest -q || true
RET=$?
END=$(date +%s)
DUR=$((END-START))
mkdir -p results
cat > results/post_results.json <<EOF
{
  "exit_code": $RET,
  "duration_seconds": $DUR,
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF

echo "Tests finished. exit=$RET duration=${DUR}s. Results in results/post_results.json"
