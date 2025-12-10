#!/usr/bin/env bash
set -e
./run_tests.sh
python tools/aggregate_results.py || true
