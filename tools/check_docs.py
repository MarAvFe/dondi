#!/usr/bin/env python3
"""Check the requirement and design docs: controlled words, requirement IDs, ADR fields, STE sentence length.

Stdlib only, so it runs before the project has a Python environment. Exit 0 = pass. (CONSTRAINTS C-7)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DESIGN_DOCS = [
    *DOCS.glob("*.md"),
    *DOCS.glob("decisions/*.md"),
    *DOCS.glob("contracts/*.md"),
    *DOCS.glob("milestones/*.md"),
    ROOT / "CLAUDE.md",
    ROOT / "CONSTRAINTS.md",
]
# Words the brief replaces ("ride", "statistics", "function") plus glossary bans.
BANNED = re.compile(r"\b(trips?|journeys?|insights?|features?|geofences?)\b", re.IGNORECASE)
FAMILIES = "LOC|DEV|DRV|COM|CTL|STA|API|ACC|DAT|OPS|PRV|LATER"
ID_REF = re.compile(rf"\b(?:{FAMILIES})-\d{{2}}\b")
REQ_HEAD = re.compile(rf"^### ((?:{FAMILIES})-\d{{2}}) — (v1|v2|later)\b")
CRITERION = re.compile(rf"^- `((?:{FAMILIES})-\d{{2}})\.\d+`\s+(.*)")
# STE limits from the brief: 20 words per instruction, 25 per description.
MAX_STATEMENT, MAX_CRITERION = 20, 25

errors: list[str] = []


def strip_quoted(line: str) -> str:
    """Quoted words are mentions, not uses ("never 'trip'"), so the ban skips them."""
    return re.sub(r'`[^`]*`|"[^"]*"', "", line)


def sentences(text: str) -> list[str]:
    text = re.sub(r"\*\*\[(new|changed)\]\*\*", "", text)
    return [s for s in re.split(r"(?<=[.:;])\s+(?=[A-Z])", text.strip()) if s]


def words(sentence: str) -> int:
    return len([w for w in re.sub(r"`[^`]*`", "X", sentence).split() if re.search(r"\w", w)])


# 1. Controlled words. The glossary's "Words not to use" section lists them on purpose.
for path in DESIGN_DOCS:
    in_ban_list = False
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("## "):
            in_ban_list = path.name == "glossary.md" and "not to use" in line
        if not in_ban_list and (m := BANNED.search(strip_quoted(line))):
            errors.append(f"{path.relative_to(ROOT)}:{n}: banned word '{m.group(0)}' (see docs/glossary.md)")

# 2. Requirements: tag, criteria, sentence length.
req_lines = (DOCS / "requirements.md").read_text(encoding="utf-8").splitlines()
reqs: dict[str, str] = {}
criteria: dict[str, int] = {}
current = None
for n, line in enumerate(req_lines, 1):
    if line.startswith("### "):
        m = REQ_HEAD.match(line)
        if not m:
            errors.append(f"docs/requirements.md:{n}: heading needs 'ID — v1|v2|later': {line}")
            current = None
            continue
        current = m.group(1)
        reqs[current] = m.group(2)
        statement = req_lines[n] if n < len(req_lines) else ""
        for s in sentences(statement):
            if words(s) > MAX_STATEMENT:
                errors.append(
                    f"docs/requirements.md:{n + 1}: {current} statement has {words(s)} words (max {MAX_STATEMENT})"
                )
    elif m := CRITERION.match(line):
        if m.group(1) != current:
            errors.append(f"docs/requirements.md:{n}: criterion {m.group(1)} is under {current}")
        criteria[m.group(1)] = criteria.get(m.group(1), 0) + 1
        for s in sentences(m.group(2)):
            if words(s) > MAX_CRITERION:
                errors.append(
                    f"docs/requirements.md:{n}: {m.group(1)} criterion sentence has {words(s)} words (max {MAX_CRITERION})"
                )
# The LATER table rows are IDs too.
for line in req_lines:
    if m := re.match(r"^\| (LATER-\d{2}) \|", line):
        reqs[m.group(1)] = "later"

for rid, tag in reqs.items():
    if tag != "later" and not criteria.get(rid):
        errors.append(f"docs/requirements.md: {rid} has no acceptance criteria")

# 3. Every v1/v2 ID is planned; every ID mentioned anywhere exists.
plan = (DOCS / "plan.md").read_text(encoding="utf-8")
for rid, tag in reqs.items():
    if tag in ("v1", "v2") and rid not in plan:
        errors.append(f"docs/plan.md: {rid} ({tag}) is not in any milestone")
for path in DESIGN_DOCS:
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for rid in ID_REF.findall(line):
            if rid not in reqs:
                errors.append(f"{path.relative_to(ROOT)}:{n}: unknown requirement ID {rid}")

# 4. ADRs keep the decision field for the maintainer.
for adr in sorted(DOCS.glob("decisions/ADR-*.md")):
    if "Decided by maintainer:" not in adr.read_text(encoding="utf-8"):
        errors.append(f"{adr.relative_to(ROOT)}: missing 'Decided by maintainer:' field")

for e in errors:
    print(f"FAIL: {e}")
print(f"check_docs: {len(reqs)} requirement IDs, {sum(criteria.values())} criteria, {len(errors)} problems")
sys.exit(1 if errors else 0)
