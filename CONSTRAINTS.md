# Constraints

The written bar for this project. Each rule has the command that checks it. A rule without a command is a goal,
and the "Checked by" column says so. The `privacy-guard` skill protects this file: tighten freely, loosen only
with the maintainer's yes.

| ID | Rule | Checked by | From |
|---|---|---|---|
| C-1 | Every URL route is in the denial matrix. A user with no share gets no data of another subject from any route | `pytest tests/access`: `test_C_1_every_route_is_in_the_matrix` fails on a route without a row; strangers, admins without a share, anonymous users and foreign tokens get nothing | CTL-01.3 |
| C-2 | No `http://` or `https://` URL to an outside host in templates, static files or settings, except the allow list | `tools/check_egress.py`. It skips `tracker/static/tracker/vendor/` (licence URLs in comments); there the CSP (`connect-src 'self'`) and `tools/screenshot.mjs` (fails on any outside request) are the guard | P-2 |
| C-3 | Only `tracker/delivery.py` imports an HTTP client library | `tools/check_egress.py` | P-2 |
| C-4 | No analytics, crash reporting or telemetry package in the lock file | `tools/check_egress.py` deny list over `uv.lock` | Guardrail |
| C-5 | `SSID` and `BSSID` never reach the database | `pytest tests -k C_5` | P-3 |
| C-6 | Protocol tests use captured fixtures only | Review (reviewer agent) — goal, no command | A13 |
| C-7 | Requirement docs use only the controlled words; every v1/v2 ID is in the plan; every ADR has the "Decided by maintainer" field | `python3 tools/check_docs.py` (now) | Guardrail |
| C-8 | No secret-looking string in tracked files | `selftest.sh` secret scan | Guardrail |
| C-9 | No port binds to anything but `127.0.0.1` in compose files | `tools/check_egress.py` | OPS-05 |
| C-10 | The purge never runs for a month without complete aggregates | `pytest tests/rules -k DAT_05` (from M6) | DAT-05 |
| C-11 | Committed fixtures hold no real coordinates. Raw captures stay in git-ignored `tests/fixtures/raw/`; committed copies are moved to a fixed fake area by `tools/anonymize_fixture.py` | `tools/check_fixtures.py`: every committed fixture point lies inside the fake-area box; needs no real data | P-3 |

Irreversible steps need the maintainer's yes first, every time: first real-data run (T1.09), any migration on real data,
any public port, the first purge (M6), any deletion of backups.
