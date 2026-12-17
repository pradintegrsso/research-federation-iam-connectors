#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHONPATH=src python3 -m compileall -q src tests
PYTHONPATH=src python3 -m pytest tests -q
# Release archives are not Git checkouts.
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git diff --check -- .
fi
