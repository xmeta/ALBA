#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if ! command -v asciidoctor >/dev/null 2>&1; then
  echo "asciidoctor is not installed; source files are valid AsciiDoc and can be built after installation." >&2
  exit 2
fi
asciidoctor -o ALBA-2.html ALBA-2.adoc
echo "Built $ROOT/ALBA-2.html"
