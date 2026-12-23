# ADR-006 (D6): Backups

- Status: accepted
- Covers: OPS-02, OPS-03, ACC-05
- Decided by maintainer: Option 1, with the weekly encrypted cloud copy approved. (2026-12-04)
- Amended 2026-12-06: the script supports any two repositories, both nightly; see the end of this file.

## Decision

Option 1. The SQLite file is copied with the SQLite online backup, then restic sends it (encrypted) to the second site and weekly to the cloud copy.

## Context

- A usual plan: nightly copy to a second site (restic, append-only REST server), weekly encrypted cloud copy.
- Family data needs a dated restore test and an alert on failure.
- This data is on the host. An off-site copy must leave the house. The second site is at another address.

## Options

| | 1. Home server → second site nightly, → cloud weekly | 2. Home server → cloud nightly only | 3. Local copy only |
|---|---|---|---|
| Off-site | Yes, 2 sites | Yes, 1 site | No |
| Third party holds data | Cloud provider, encrypted by restic | Cloud provider, encrypted by restic | No |
| Matches the usual plan | Yes (mirror direction) | Partly | No |
| Restore speed | Fast from the second site over Tailscale | Slow (cloud speed varies) | Fast |

## Recommendation

**Option 1.**

- Each night 02:30: `tools/backup.sh` makes a SQLite online backup in `DATA_DIR/backups/`, then `restic backup` sends it to an append-only REST server at the second site.
- Each Sunday: `restic copy` to the cloud copy, folder `dondi/`. Keep 2 weekly snapshots.
- Each month (1st, 04:00): `tools/restore_test.sh` restores the latest copy into a temporary folder, checks it and compares row counts. Send an alert on failure. Record the date (OPS-03).
- The restic password lives in the data folder's volume and in the maintainer's password manager.
- The cloud provider is an external service that holds location data (encrypted). The maintainer approved it (P-2, Q9).

## Consequences

- A deleted history (ACC-05) stays in backups for up to 3 weeks. The dashboard says this.
- An append-only server at the second site means a compromised home server cannot delete old backups.
- Copy size: about 0.6 GB per year of points (ADR-003). Small for any backup disk.

## Amendment (2026-12-06)

- An operator without a second site can use a restic repository on the host (protects against a bad edit or a corrupt
  file, not a dead disk) and a restic repository in the cloud, both every night. The data is small, so nightly costs
  the same as weekly.
- A cloud copy through rclone is **not** append-only: a host that holds the cloud login can delete it. To change: add an
  append-only REST server at a second site and set it as `RESTIC_REPOSITORY_OFFSITE`.
- Retention is 7 daily and 2 weekly snapshots (the maintainer's call, 2026-12-06), so a deleted history (ACC-05) is gone from every copy within about 3 weeks. To change: `--keep-daily` and `--keep-weekly` in `tools/backup.sh`, then this line, ACC-05.1 and OPS-02.2.
- The failure alert (OPS-02.3) is optional: set `BACKUP_PING_URL`. Without it, the monthly restore test and the `dondi_backup_age_seconds` metric are the only signals.
