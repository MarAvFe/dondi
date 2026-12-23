---
name: privacy-guard
description: Keep dondi's written privacy and quality bar (CONSTRAINTS.md) from being quietly lowered. Use before finishing any change that touches CONSTRAINTS.md, tests/access/, tools/check_*.py, selftest.sh, CI workflows, settings allow lists, or the visible_subjects() function. Not for ordinary code changes that leave those alone.
---

<!-- Adapted from addyosmani/agent-skills@bcab6a1, skills/constraint-driven-development (MIT), via another
     repository of the maintainer. Rewritten for a location server. Notice: ../../THIRD_PARTY_NOTICES.md -->

# Privacy guard

`CONSTRAINTS.md` is this project's bar: each rule, the command that checks it, where it runs. The failure it
prevents is not clever cheating. It is an agent that meets a red check and takes the cheapest road to green.
Here a weak check leaks a child's location.

## When a check fails

Fix the code, not the check. A check is wrong only if you can name the false positive exactly, for example
"`check_egress.py` matched the OSM attribution URL in a comment". Then narrow the rule for that case, add a test that
proves a real violation still fails, and say so in the commit message.

## Watch the diff for a weaker bar

Before you finish, run `git diff` against the branch point and look for:

1. A route removed from the denial matrix, or a route added without a matrix entry.
2. A query that reads location tables without `visible_subjects()`.
3. A new host in an egress allow list, or a new HTTP client import outside `tracker/delivery/`.
4. A test made easier or deleted in `tests/access/`, `tests/ingest/` or `tests/rules/`.
5. A CI or self-test step removed or made non-blocking (`|| true`, `continue-on-error`).
6. A row removed from `CONSTRAINTS.md`, or a rule softened in `CLAUDE.md`.

Tightening is silent. Loosening is loud: name it to the maintainer, with the reason, before any commit.

## Changing the bar on purpose

1. Write the rule in `CONSTRAINTS.md` with the command that checks it.
2. Implement it with a test that plants a violation and sees it fail.
3. If the current tree fails for reasons the change did not cause, record today's state and hold that line.

## Circularity

Checks that the agent also wrote prove less than outside ones. Keep the Django system checks, mypy and the
real-app fixtures as outside evidence. A human (the maintainer) owns `CONSTRAINTS.md`.
