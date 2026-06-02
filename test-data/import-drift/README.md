# test-data/import-drift/

Fixtures for the **import layer**: the schema-validation gate (`05-excel-specification.md`)
and the **two-zone secure/unsecure obfuscator** (`07-ferpa-security.md`). The matcher
fixtures in `../synthetic-f24/` deliberately skip this path (they're the normalized,
post-import representation), so these exist to exercise the most FERPA-sensitive code in
the system: what happens when a source export **drifts** and fails validation.

This reproduces the real incident from the working sessions — *"OAS filtered it in a
specific way that had suited them, but it screwed us over... a different format of the
Excel sheet."*

All data here is **synthetic** (the SSNs, NetIDs, and grades are made up). The fixtures
are CSV, not `.xlsx`, because `.gitignore` blocks `*.xlsx` outside `tests/fixtures/` (they
may carry PII) and CSVs are diff-friendly. A thin shim can emit `.xlsx` for tests that need
to exercise `openpyxl` directly.

## Files

| File | Role |
|------|------|
| `oas_grades_2025_good.csv` | Well-formed OAS export. **Passes** the schema gate → goes straight to the production importer in the secure zone. |
| `oas_grades_2026_drift.csv` | Drifted export. **Fails** the gate: identifier/grade/GPA columns renamed (`VUNetID`→`NetID`, `Grade`→`Final Grade`, `Overall GPA`→`Cumulative GPA`), `Section` dropped, course numbers `CS`-prefixed, and an **unexpected `SSN` column** added. |
| `expected_validation.json` | What the schema-validation gate should report for each file (missing-required, unexpected columns, routing). |
| `obfuscate_reference.py` | Runnable reference obfuscator — the executable spec of the two-zone scrubber. |
| `oas_grades_2026_drift.obfuscated.csv` | Golden output: the scrubbed sample that is safe to send to the **unsecure** zone for format diagnosis. Regenerate with the script. |

## The flow this exercises

```
upload  ──►  schema-validation gate
                │ pass ─► production importer (SECURE zone, real data)
                │ fail ─► obfuscate_sample()  ─►  obfuscated CSV (SAFE)
                                                      │
                                  non-FERPA LLM diagnoses the drift, proposes
                                  oas_2026 importer  ─►  reviewed, committed,
                                  and run ONLY in the secure zone on real data
```

The real file never leaves the secure zone; only the obfuscated sample does.

## Why "scrub by default" matters (the key safety property)

`obfuscate_reference.py` keeps values only for a small allowlist of **non-PII structural
columns** (course / section / semester). Everything else — known PII **and any column it
has never seen** — is scrubbed. That's deliberate: the file is failing validation *because
its shape changed*, so an allowlist of "known PII columns to remove" is exactly the wrong
posture — the unexpected `SSN` column would sail through. Scrub-by-default catches it.

The scrubber also:
- collapses every grade to a constant (`A`) and every GPA to `0.00`, so individual values
  are unrecoverable (no per-row signal), and
- replaces identifiers with row-index-derived tokens (`redacted0000`, …), never derived
  from the real value, so the mapping is non-reversible.

## Run it

```bash
python3 obfuscate_reference.py oas_grades_2026_drift.csv
# writes oas_grades_2026_drift.obfuscated.csv and asserts:
#   (1) no NetID/SSN/identifier value survives anywhere in the output
#   (2) grade/GPA columns are collapsed to a single constant
```

The format is still fully diagnosable from the obfuscated sample (column names, the
`CS`-prefixed course values, the missing `Section`, the stray `SSN` column are all
visible) — which is the whole point: a non-FERPA tool can propose the new importer
without ever seeing a real grade, GPA, NetID, or SSN.
