# Synthetic F24 Scenario

Real F24 data isn't available yet. This synthetic dataset is small (3 courses, 8 students)
but designed to exercise the same edge cases the real coverage test will hit — including
the **offer/decline re-match loop**, which is the original "students fall through the
cracks" failure mode the whole system exists to prevent.

Course numbers are stored in the **canonical bare form** (`2212`, not `CS2212`) to match
the database schema and importer specs (see `05-excel-specification.md` →
*Course-Number Normalization*).

## Cast

3 courses, 5 open slots after the returning-grader pre-process:

| Course | Title | Capacity | Open after REDCap |
|--------|-------|----------|-------------------|
| 2212 | Discrete Math | 2 | 1 (alice1 returning) |
| 3250 | Algorithms | 2 | 2 |
| 3251 | Intermediate SW Design | 1 | 1 |

8 students total:

| VUNetID | Role | Notes |
|---------|------|-------|
| alice1 | Returning grader | Placed in 2212 via REDCap pre-process |
| bob2 | New applicant | Wants 2212; backup 3250 |
| carla3 | New applicant | Wants 3250; backup 3251 |
| david4 | New applicant | Wants 3251; backup 3250 (but faculty ranks him 2 there) |
| eve5 | New applicant (**undergraduate**) | Wants 2212 only — **falls through if not placed** |
| frank6 | New applicant | `do_not_hire=true` — must be excluded |
| greta7 | New applicant | Faculty rank-3 for her only choice — must be excluded |
| henry8 | New applicant | Wants 3250 only; faculty rank-2 backup — **loses initially, then backfills a decline** |

Graders span undergraduates **and** masters (per the Sep 5 session). eve5 is an
undergraduate grader so the coverage test exercises both populations.

## Round 1 — initial match (`ground-truth-assignments.csv`)

5 placements:
- alice1 → 2212 (returning)
- eve5 → 2212
- bob2 → 3250
- carla3 → 3250
- david4 → 3251

The coverage test asserts the new system places **all 5** somewhere qualifying. Specific
course identity is not required — david4 could land in 3250 instead and the test still
passes, as long as no one in this list is left unplaced.

frank6 and greta7 are **not** in ground truth — they should remain unplaced. henry8 is also
unplaced in round 1 (3250 fills with its two faculty rank-1 picks, bob2 and carla3, before
the matcher reaches rank-2 henry8). The test does not require their placement.

## Round 2 — offer/decline re-match (`declines.csv` → `ground-truth-declines.csv`)

After offers go out, **bob2 declines 3250** (`declines.csv`). This re-opens one 3250 slot.
The re-match loop (`rematch_on_declines`, see `04-matching-algorithm.md`) removes bob2 from
the pool and re-runs the matcher on the affected course: 3250 now proposes to its next
ranked, still-unplaced candidate — **henry8** (rank-2) — who holds it. david4 stays in
3251 (his 1st choice) and does not move.

Final placed set after the decline (`ground-truth-declines.csv`):
- alice1 → 2212, eve5 → 2212, carla3 → 3250, **henry8 → 3250**, david4 → 3251
- bob2 is now unplaced (declined)

The re-match coverage test asserts that the re-opened slot is **backfilled** and no
remaining qualified applicant is left to fall through. This is the flagship behavior — the
legacy process had no programmatic way to handle declines, and students fell through.

## Edge cases this dataset exercises

1. **Returning-grader pre-process** — alice1 is placed via REDCap CSV before the matcher runs; 2212 capacity drops to 1 before GS sees it. (Tests that the matcher subtracts returning graders from open slots — if it doesn't, it over-fills 2212 and bob2 never falls to 3250.)
2. **`do_not_hire` exclusion** — frank6 has the flag and must never appear in any assignment.
3. **Faculty rank-3 exclusion** — greta7 is ranked 3 in 3250 (her only application) and must be unplaced.
4. **Single-choice student** — eve5 only applied to 2212. The matcher must place her there, not bump her for a higher-GPA candidate who has other options.
5. **Tiebreaker resolution** — eve5 and bob2 are both faculty rank-1 for 2212; eve5 wins via grade+GPA tiebreaker (A + 3.90 vs A− + 3.80), with NO previous-grader factor. This is also why eve5 doesn't fall through.
6. **Faculty-proposing GS reject** — 3251 proposes to carla3, but carla3 holds her 3250 offer (her actual 1st choice) and rejects 3251, so 3251 falls to its rank-1 second pick, david4.
7. **A student gets a backup** — bob2 wanted 2212 but loses the tiebreaker to eve5, so he ends up in 3250 (his 2nd choice). Still placed.
8. **Undergraduate grader** — eve5 is an undergraduate; the coverage test must place her (graders are undergrads + masters).
9. **Offer/decline re-match (Round 2)** — bob2 declines 3250; henry8 backfills the re-opened slot. Exercises the decline loop end-to-end.

## How to use

The coverage test pseudocode (see `08-testing-strategy.md`) becomes concrete here:

```python
load_synthetic_f24()
place_returning_graders_from_redcap("F24")   # places alice1
results = run_stable_matching("F24")          # faculty-proposing GS on open slots

# Round 1 coverage
actual_placed = set(load_csv("ground-truth-assignments.csv")["vunetid"])
predicted_placed = set(results.assignments.keys()) | {"alice1"}
missed = actual_placed - predicted_placed
assert not missed, f"Round-1 coverage failure: {missed}"

# Round 2: apply declines and re-match
declines = [(r["vunetid"], r["course"]) for r in load_csv("declines.csv")]
results = rematch_on_declines("F24", declines)

final_placed = set(load_csv("ground-truth-declines.csv")["vunetid"])
predicted_final = set(results.assignments.keys()) | {"alice1"}
missed2 = final_placed - predicted_final
assert not missed2, f"Decline re-match coverage failure: {missed2}"
assert "henry8" in predicted_final, "decline did not backfill the re-opened slot"
```

## When real F24 data lands

Drop it in `test-data/f24/` alongside this directory. Wire the coverage test to run against
both — the synthetic set stays as a fast, deterministic regression check; the real F24 set
becomes the canonical bar. Store course numbers in the same canonical bare form.
