#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHONPATH=src python3 -m compileall -q src tests
PYTHONPATH=src python3 -m pytest tests -q
git diff --check -- .
