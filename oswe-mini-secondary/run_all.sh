#!/bin/sh
echo "Run full integration test suite (POSIX)"
pytest -q --maxfail=1
