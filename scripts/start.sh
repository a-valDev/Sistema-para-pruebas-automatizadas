#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
  python3.12 -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3, 12), "Python 3.12 requerido"'
if [ ! -f .venv/qa-dependencies.sha256 ] || ! cmp -s requirements-lock.txt .venv/qa-dependencies.sha256; then
  .venv/bin/python -m pip --disable-pip-version-check --no-cache-dir install -r requirements-lock.txt
  cp requirements-lock.txt .venv/qa-dependencies.sha256
fi
printf 'QA Workbench: http://127.0.0.1:8765\n'
exec .venv/bin/python -B -m backend
