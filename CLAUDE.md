# Grade-Match — Notes for Claude Code Agents

This file orients agents working on this codebase. Read it first.

## What this project is

A replacement for Vanderbilt CS's legacy Microsoft Access database that assigns ~150 grad students to grading positions each Fall. The driving constraint is the **Fall hiring cycle**: a usable MVP is needed in ~3 weeks, not 15.

## Doc-read order

1. `README.md` — high-level overview
2. `01-project-overview.md` — architecture + **Non-Goals** (read these — there are deliberate non-integrations)
3. `04-matching-algorithm.md` — note the matcher is **faculty-proposing** and **does not** include a previous-grader tiebreaker
4. `07-ferpa-security.md` — read the **Two-Zone Ingestion** section before touching any importer code
5. `05-excel-specification.md` — REDCap + Kuali + OAS sources, **versioned-importer-per-year** pattern
6. `00-quick-start.md` — implementation order
7. `06-implementation-checklist.md` — 3-week MVP, then post-MVP tail
8. `08-testing-strategy.md` — see the Fall 2024 **coverage** test (NOT identity-match)

## Two architectural gotchas that bite if missed

### 1. Faculty-proposing Gale-Shapley, no previous-grader bonus

Returning graders are placed **before** this matcher runs, via a REDCap pre-process. They never appear in the matcher's input. There is no `+100 previous_grader` tiebreaker — if you see one in an earlier draft of the code or spec, that's stale.

### 2. Two-zone (secure / unsecure) ingestion

When an Excel file fails schema validation, you do **not** send it to an LLM or any external tool. You run it through an obfuscator (scrub grades + PII), send only the **obfuscated sample** to a non-FERPA tool for format diagnosis, then run the proposed importer code against the real file **only in the secure zone**. See `07-ferpa-security.md` for the gate function.

## Success criterion

`tests/critical/test_fall_2024_coverage.py` — every student who was placed in F24 gets placed somewhere qualifying when F24 inputs are replayed. **Coverage**, not assignment identity. Identity-match % is a diagnostic only.

## Test data

Real F24 data is not yet available. Use the synthetic dataset in `test-data/synthetic-f24/` to drive development and pass the coverage test:

- `courses.csv`, `students.csv`, `applications.csv`, `grades.csv`, `faculty-rankings.csv`, `returning-graders.csv`
- `ground-truth-assignments.csv` — the set the coverage test must reproduce
- `scenario.md` — what edge cases this dataset exercises

When real F24 data lands, drop it alongside as `test-data/f24/` and switch the test fixture. The synthetic set should keep passing too.

## Non-goals (do not "helpfully" add)

Per Sep 5 working session — these are deliberately excluded:
- No Brightspace integration
- No HR system integration (I-9 stays manual)
- No SSO/SAML for MVP (local authorized-users list is fine at 2–5 users)
- No cloud deployment for MVP (AWS is deferred — see `01-project-overview.md`)

A future contributor adding any of these without checking with Julie will break the project's quiet-launch posture.

## People

- **Julie Johnson** — Assoc Dean for Academic Affairs, current owner of the legacy Access DB, primary domain expert
- **Carter Connolly** — CS financial coordinator, day-to-day operator
- **Graham** — faculty lead, taking over from Julie
- **Chad** — Graham's staff counterpart
- **Simon Lupin** — CCC, early architecture input
- **Jesse Spencer-Smith** — project sponsor (DSI)

## Transcripts vs spec

The spec docs (Oct 17, 2025) were edited on 2026-06-02 to reconcile with three working-session transcripts in `transcripts/`. If you spot another drift, flag it — don't silently "fix" the spec.
