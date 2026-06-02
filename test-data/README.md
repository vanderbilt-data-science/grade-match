# test-data/

Test fixtures for the matching pipeline. Real F24 data is not yet available; use the synthetic set to develop against and to satisfy the Fall 2024 coverage test.

## Contents

- `synthetic-f24/` — small, hand-designed scenario for the **matcher**. 3 courses, 8 students. Round 1 has 5 expected placements (`ground-truth-assignments.csv`); Round 2 applies a decline (`declines.csv`) and expects a backfill (`ground-truth-declines.csv`). Exercises returning-grader pre-process, `do_not_hire`, rank-3 exclusion, single-choice student, tiebreaker (no previous-grader factor), faculty-proposing GS rejection, an undergraduate grader, and the **offer/decline re-match loop**. See `synthetic-f24/scenario.md`.
- `import-drift/` — fixtures for the **import layer**: a well-formed OAS export, a drifted one that fails the schema-validation gate, and a runnable reference obfuscator that produces the safe sample for the two-zone (secure/unsecure) flow. Exercises the most FERPA-sensitive code path. See `import-drift/README.md`.

## Format

CSVs, not XLSX. Easier to diff, easier to hand-edit. Course numbers are stored in the **canonical bare form** (`2212`, not `CS2212`) — see `05-excel-specification.md` → *Course-Number Normalization*.

These CSVs are the **normalized, post-import** representation (columns match the DB, not the raw Kuali/OAS Excel headers), and the coverage test reads them directly into the algorithm's data structures. They therefore exercise the matcher but **not** the Excel/REDCap import layer. Import-layer correctness needs its own fixtures: representative `.xlsx`/REDCap-CSV samples in the real export shape (including at least one malformed/format-drifted sample to drive the schema-validation gate and the two-zone obfuscator — see `07-ferpa-security.md`). Those are not yet present; add them with the importer work.

## When real F24 data lands

1. Anonymize names + EmplIDs (replace with synthetic VUNetIDs that don't map to real students).
2. Drop into a sibling directory: `test-data/f24/` with the same file layout as `synthetic-f24/`.
3. Wire the coverage test to run both — synthetic stays as a deterministic regression check; real F24 becomes the canonical bar.
4. Do **not** commit real un-anonymized data to git, even in a private repo. The `.gitignore` should already cover this; verify before pushing.
