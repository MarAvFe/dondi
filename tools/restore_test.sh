#!/usr/bin/env bash
# OPS-03: prove the newest backup restores. Reads only; writes to a temporary folder.
#   tools/restore_test.sh             newest snapshot of RESTIC_REPOSITORY (or the newest local copy if unset)
#   tools/restore_test.sh --offsite   newest snapshot of RESTIC_REPOSITORY_OFFSITE
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
export PATH="$HOME/tools/bin:$PATH"
DATA_DIR="${DATA_DIR:-${DATA_DIR_HOST:-./data}}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
REPO="${RESTIC_REPOSITORY:-}"
[ "${1:-}" = --offsite ] && REPO="${RESTIC_REPOSITORY_OFFSITE:?RESTIC_REPOSITORY_OFFSITE not set}"
if [ -n "$REPO" ]; then
  # restoring through restic is the real test: it proves the password, the repository and the file
  RESTIC_REPOSITORY="$REPO" restic restore latest --tag dondi --target "$TMP/restic" >/dev/null
  LATEST="$(find "$TMP/restic" -name 'dondi-*.sqlite3' | head -1)"
else
  LATEST="$(ls -1t "$DATA_DIR"/backups/dondi-*.sqlite3 2>/dev/null | head -1 || true)"
fi
[ -n "$LATEST" ] || { echo "no backup found"; exit 1; }
mkdir "$TMP/db" && cp "$LATEST" "$TMP/db/dondi.sqlite3"
if command -v uv >/dev/null; then
  DATA_DIR="$TMP/db" DJANGO_DEBUG=1 uv run python manage.py migrate --check >/dev/null
else  # the server has no uv: use the image
  docker compose run --rm --no-deps -v "$TMP/db:/restore" -e DATA_DIR=/restore app python manage.py migrate --check >/dev/null
fi
python3 - "$TMP/db/dondi.sqlite3" "$DATA_DIR/dondi.sqlite3" <<'PY'
import sqlite3, sys
r, live = (sqlite3.connect(f"file:{p}?mode=ro", uri=True) for p in sys.argv[1:3])
assert r.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
q = "SELECT count(*), max(recorded_at) FROM tracker_point"
print("backup:", r.execute(q).fetchone(), " live:", live.execute(q).fetchone())
PY
echo "RESTORE TEST PASS (${REPO:-local copy}: $(basename "$LATEST"))"
