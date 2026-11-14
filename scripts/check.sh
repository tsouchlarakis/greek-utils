#!/usr/bin/env bash
# Repo gate: tests, plus lint on the code that is held to it (the reader package and
# the CLI entry point; older modules predate the lint setup).
set -euo pipefail
cd "$(dirname "$0")/.."
# This run's own basetemp: pytest keeps only the 3 newest per-user temp dirs, so a
# concurrent pytest elsewhere on the Mac could delete this run's tmp_path (ops#541).
basetemp="$(mktemp -d "${TMPDIR:-/tmp}/greek-utils-gate.XXXXXX")"
trap 'rm -rf "$basetemp"' EXIT
uv run pytest -q --basetemp "$basetemp/pytest"
uv run ruff check greek_utils/reader greek_utils/cli.py tests
