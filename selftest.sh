#!/usr/bin/env bash
# One command for "does it work". Prints SELFTEST PASS and exits 0 only when every check passes.
set -uo pipefail
cd "$(dirname "$0")"
unset VIRTUAL_ENV  # a venv from another project confuses uv
fail=0
step() { echo "== $1"; shift; "$@" || { echo "!! failed: $*"; fail=1; }; }

step "format (ruff)" uv run --quiet ruff format --check .
step "lint (ruff)" uv run --quiet ruff check .
step "tests (pytest)" uv run --quiet pytest -q -p no:cacheprovider
step "migrations match models" env DJANGO_DEBUG=1 uv run --quiet python manage.py makemigrations --check --dry-run
step "docs (C-7)" python3 tools/check_docs.py
step "egress (C-2, C-3, C-4, C-9)" python3 tools/check_egress.py
step "fixtures (C-11)" python3 tools/check_fixtures.py
step "shell syntax" bash -n tools/get_map.sh tools/backup.sh tools/restore_test.sh

# C-8: no secret-looking string in files git tracks or would add.
secrets_found() {
  git ls-files --cached --others --exclude-standard -z \
    | xargs -0 grep -nIE '(BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|tskey-[A-Za-z0-9-]{20,}|DJANGO_SECRET_KEY=[^ #]{8,})' \
    -- 2>/dev/null
}
echo "== secrets (C-8)"
if secrets_found; then echo "!! secret-looking strings above"; fail=1; fi

if [ $fail -eq 0 ]; then echo "SELFTEST PASS"; else echo "SELFTEST FAIL"; fi
exit $fail
