---
name: ste-docs
description: Write or edit dondi requirement and design documents (docs/requirements.md, docs/decisions/, docs/architecture.md, docs/data-model.md, docs/plan.md, docs/contracts/, docs/milestones/) in ASD-STE100 style with the project's controlled words. Use for any change to those files. Not for code comments, CLAUDE.md, the CHANGELOG or Spanish family text.
---

# STE docs

The maintainer asked for ASD-STE100 style so that requirements are short, testable and use one word per thing.
Mixed words ("trip" here, "ride" there) make two requirements look different when they are one.

## Rules

1. Active voice. One instruction per sentence.
2. Max 20 words in an instruction. Max 25 words in a description.
3. Use only the words in `docs/glossary.md` for project things. Never "trip", "insights", "feature", "geofence".
4. When you use a word that is probably not in the STE dictionary, add it to the glossary with "not STE?".
   You cannot check the licensed dictionary; say so instead of guessing.
5. Use numbers and units: "within 10 s", "45 min", "100 m". Never "quickly", "soon", "near".
6. Each requirement has an ID, a release tag (v1, v2, later) and acceptance criteria with IDs (`LOC-05.2`).
7. Each criterion is one testable sentence. A test with that ID in its name must be able to prove it.
8. Tables are better than long paragraphs for options and trade-offs.
9. Each ADR has: status, covers (IDs), "Decided by the maintainer" (empty until he answers), context, options, recommendation, assumptions with the cheapest test.

## Check

Run `python3 tools/check_docs.py`. It checks controlled words, sentence length in requirements, IDs and ADR fields.
Fix the text, not the checker (see `privacy-guard` for when a check may change).
