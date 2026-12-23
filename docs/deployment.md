# Deployment

The product docs are generic. This file holds the setup steps. It is a guide, not a
requirement document.

## Setup options

| Option | Default | How |
|---|---|---|
| Data folder | `./data` | `DATA_DIR_HOST` in `.env`. It holds the SQLite file, the map file and the local backups. `APP_UID` and `APP_GID` must own it |
| Encryption at rest | off | Put `DATA_DIR` on an encrypted volume (for example a LUKS file mounted after boot). The app needs no change. If the volume is closed, the database cannot open and the phone app keeps its points (F7) |
| Push alerts | off | Run ntfy on the tailnet. Set `NTFY_URL` and `NTFY_TOKEN`. Each user sets a topic on the profile page |
| Public URL | none | Not supported. Use `tailscale serve` |

## Steps

1. Copy `.env.example` to `.env`. Set `DJANGO_SECRET_KEY`, `DATA_DIR_HOST`, `APP_UID`, `APP_GID`, `ALLOWED_HOSTS` (the `ts.net` name) and `PUBLIC_URL`.
2. Put the map file at `DATA_DIR/map.pmtiles` (see `tools/get_map.sh`).
3. `docker compose up -d --build`.
4. `docker compose exec app python manage.py createsuperuser`, then make users on `/admin/`.
5. `tailscale serve --bg --https=443 http://127.0.0.1:8470`.
6. Each user logs in, opens "Teléfonos", and scans the QR code with OwnTracks.

## Backups

`tools/backup.sh` runs each night. It makes an online SQLite backup into `DATA_DIR/backups/`, then sends it with
restic to up to two repositories: `RESTIC_REPOSITORY` (a folder on the host) and `RESTIC_REPOSITORY_OFFSITE`
(off site, for example `rclone:<remote>:<folder>/dondi-restic`). Restic encrypts before anything leaves the host,
so the cloud provider holds only ciphertext. A failing off-site upload does not stop the local copy, but the run
still ends with an error.

1. Install `restic` and `rclone` (the script also looks in `~/tools/bin`). Use the rclone release from rclone.org,
   not an old distribution package: support for some cloud providers breaks in old builds.
2. Make the password: `install -d -m 700 ~/.config/dondi; head -c 32 /dev/urandom | base64 > ~/.config/dondi/restic.pass; chmod 600 ~/.config/dondi/restic.pass`.
   **Copy it to your password manager.** Without it the backups cannot be read.
3. For the off-site copy, run `rclone config` once to make the remote, and set `RCLONE_CONFIG` to its file.
4. Fill the `RESTIC_*` lines in `.env`, then run `tools/backup.sh --init` once.
5. Cron, for example `30 2 * * * flock -n /tmp/dondi-backup.lock /path/to/dondi/tools/backup.sh >> /path/to/dondi/data/backup.log 2>&1`
   and `0 4 1 * * /path/to/dondi/tools/restore_test.sh >> /path/to/dondi/data/backup.log 2>&1`.

Retention is 7 daily and 2 weekly snapshots (the oldest is about 3 weeks old). Local copies older than 7 days are deleted once the first repository
holds the newest one. On Sundays the script also prunes and reads 10% of the data (`restic check`). Set
`BACKUP_PING_URL` to a healthchecks.io-style URL to get an alert when a night is missed or fails.

`tools/restore_test.sh` restores the newest snapshot through restic into a temporary folder, checks the migrations,
runs `PRAGMA integrity_check` and compares the point count with the live database. `--offsite` tests the off-site
repository instead. A restore is the only test that proves the password and the repository work.

## Metrics

`GET /metrics` gives Prometheus text: points and rejects in the last hour, push errors, open gaps and backup age.
It shows totals only. It needs the API token of a staff user (make one on `/tokens/`).

## Recommended host security (outside this project)

- A Tailscale ACL that lets phones reach only the tracker port.
- Android "Always-on VPN" for Tailscale; no battery optimization for OwnTracks and Tailscale.
- Manual monthly image updates; keep the previous image for one cycle.

## Upgrading from the name `tracklytics`

Before the first start of the renamed version, stop the stack and run `mv data/tracklytics.sqlite3 data/dondi.sqlite3`
(also move the `-wal` and `-shm` files if they exist, and rename `data/backups/tracklytics-*` to `dondi-*`).
The metric prefix changed from `tracklytics_` to `dondi_`; change any Prometheus rule that uses the old one.
From a new folder, Compose makes new containers: stop the old stack first so port 8470 is free.
