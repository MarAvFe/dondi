#!/usr/bin/env bash
# OPS-02: a consistent copy of the database (SQLite online backup), then restic into up to two repositories.
#   tools/backup.sh          nightly run: copy, restic backup, retention, Sunday check
#   tools/backup.sh --init   create the repositories (refuses to touch one that exists)
#
# Env (from .env): DATA_DIR, RESTIC_PASSWORD_FILE, RESTIC_REPOSITORY (first copy, e.g. a folder on the host),
# RESTIC_REPOSITORY_OFFSITE (second copy, e.g. rclone:<remote>:path), BACKUP_PING_URL (optional dead-man's switch).
#
# Retention is 7 daily + 2 weekly snapshots and nothing older: a history the user deletes (ACC-05) must be
# gone from every copy within about 3 weeks. Local copies in DATA_DIR/backups keep 7 days, and only once the
# first restic repository holds the newest one.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
export PATH="$HOME/tools/bin:$PATH"  # restic and rclone installed without root
DATA_DIR="${DATA_DIR:-${DATA_DIR_HOST:-./data}}"
DB="$DATA_DIR/dondi.sqlite3"
OUT_DIR="$DATA_DIR/backups"
KEEP_LOCAL_DAYS=7
REPOS=()
[ -n "${RESTIC_REPOSITORY:-}" ] && REPOS+=("${RESTIC_REPOSITORY}")
[ -n "${RESTIC_REPOSITORY_OFFSITE:-}" ] && REPOS+=("${RESTIC_REPOSITORY_OFFSITE}")

if [ "${1:-}" = --init ]; then
  for r in "${REPOS[@]}"; do
    # init refuses an existing repository, so a failed network check cannot overwrite one
    RESTIC_REPOSITORY="$r" restic cat config >/dev/null 2>&1 || RESTIC_REPOSITORY="$r" restic init
  done
  exit 0
fi

notify_ping() { [ -n "${BACKUP_PING_URL:-}" ] && curl -fsS -m 10 --retry 3 -o /dev/null "${BACKUP_PING_URL}$1" || true; }
trap 'notify_ping /fail' ERR

OUT="$OUT_DIR/dondi-$(date +%Y%m%d-%H%M%S).sqlite3"
mkdir -p "$OUT_DIR"
python3 - "$DB" "$OUT" <<'PY'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst)  # safe while the app writes (WAL)
assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
print("copy ok:", sys.argv[2], dst.execute("SELECT count(*) FROM tracker_point").fetchone()[0], "points")
PY

if [ ${#REPOS[@]} -eq 0 ]; then
  echo "RESTIC_REPOSITORY not set: local copy only (OPS-02.1 needs a second copy)." >&2
  notify_ping /fail
  exit 1
fi

sunday=0; [ "$(date +%u)" = 7 ] && sunday=1
failed=0
for i in "${!REPOS[@]}"; do
  export RESTIC_REPOSITORY="${REPOS[$i]}"
  echo "== restic: ${RESTIC_REPOSITORY}"
  # --group-by: restic groups by path by default, and each copy has its own file name, so nothing would ever expire
  if restic backup --tag dondi "$OUT" \
     && restic forget --tag dondi --group-by host,tags --keep-daily 7 --keep-weekly 2 $([ $sunday = 1 ] && echo --prune) \
     && { [ $sunday = 0 ] || restic check --read-data-subset=10%; }; then
    # one failing repository must not stop the other one: the local copy still protects while the cloud is down
    if [ "$i" = 0 ]; then find "$OUT_DIR" -name 'dondi-*.sqlite3' -mtime +$KEEP_LOCAL_DAYS -delete; fi
  else
    echo "!! failed: ${RESTIC_REPOSITORY}" >&2
    failed=1
  fi
done
if [ $failed = 1 ]; then notify_ping /fail; exit 1; fi
notify_ping ""
