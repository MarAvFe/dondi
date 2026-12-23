# ADR-003 (D3): Host and encryption at rest

- Status: accepted
- Covers: OPS-01, OPS-02, DAT-04
- Decided by maintainer: No encryption work now. Encryption at rest is a setup option of the deployment, not a development task. (2026-12-04)

## Decision

The app keeps all state in one folder (`DATA_DIR`). The setup guide tells the admin how to put that folder on an encrypted volume. The app does not create or open volumes. Backups are always encrypted (ADR-006). See [deployment.md](../deployment.md).

## Context

| Host | Assumed facts |
|---|---|
| Home server | Small machine, wired. It also runs other services |
| Second-site server | Small machine at another site. Its network is less reliable |
| New server | Does not exist. Cost, and one more machine to patch |

Load estimate: 4 phones × 1,500 points per day ≈ 2.2 M points per year ≈ 0.6 GB per year with indexes. Small for any host.

Risk of an unencrypted drive: a thief or a repair shop gets the full history. History shows home, school, work and daily
times of each family member. Encryption at rest does not help against a running-system attack. Root on the host can read
an open volume. Tailscale ACLs, few services, and updates reduce that risk.

## Options

| | 1. Full-disk LUKS | 2. LUKS file volume for tracker data only | 3. ext4 `fscrypt` folder | 4. Encrypted backups only |
|---|---|---|---|---|
| Protects at rest | All of the host | Tracker data | Tracker data | Backups only |
| Work | Reinstall the host | 1 file, 1 mount, no repartition | Needs the ext4 `encrypt` flag on the root file system | None |
| Reversible | No | Yes: delete the file | Hard: flag stays | Yes |
| After reboot | Passphrase at boot (console or Dropbear SSH) or TPM | Admin opens the volume over SSH. Until then the server returns 503 and phones queue (F7) | Admin unlocks the folder | Nothing |
| Effect on other services | All wait at boot | None | None | None |

Application-level column encryption: not an option. PostGIS cannot index encrypted positions.

## Recommendation

**The home server, with option 2 plus option 4.** (Superseded in part by the decision above: SQLite, and encryption is a setup option.)

- A LUKS file of 20 GB (`/srv/tracker.luks`), opened manually after each boot with a passphrase.
- PostgreSQL data, server secrets and the dump staging folder live in it.
- Compose starts the database only if the mount exists (OPS-01.1). The POST returns 503 until then.
- An ntfy message to the maintainer says "tracker locked" after a boot.
- Backups are restic, so they are always encrypted (ADR-006).
- A short raw-point retention reduces what a thief can get (ADR-009).

Reason against the second-site server: a less reliable network. Reason against a new server: cost and upkeep,
for a load that the home server carries easily.

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A6 | The host reboots seldom (less than once per month), so manual unlock is acceptable | Read `last reboot` on the host |
| A10 | A loop-mounted LUKS file adds no visible latency for this load | Run `pgbench` 1 min on the volume and on the plain disk |
