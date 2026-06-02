#!/usr/bin/env python3
"""
Reference implementation of the two-zone obfuscator (see 07-ferpa-security.md).

When an uploaded file FAILS the schema-validation gate (05-excel-specification.md),
we must NOT send the real file to any non-FERPA tool to diagnose the format change.
Instead we produce an *obfuscated sample* that preserves the file's STRUCTURE (column
names, shape, a few rows) so a non-FERPA LLM can propose a new importer — while
guaranteeing no real student PII or grades leave the secure zone.

Design principle (the important one): **scrub by default**. Only a small allowlist of
non-PII *structural* columns (course number, section, semester) keep their values. Every
other column — known PII *and unknown columns we've never seen* — is scrubbed. This is
what makes the obfuscator safe against the exact thing that triggers it: a drifted file
with a brand-new column (e.g. the unexpected `SSN` column in oas_grades_2026_drift.csv).

Run:
    python3 obfuscate_reference.py oas_grades_2026_drift.csv
writes oas_grades_2026_drift.obfuscated.csv and asserts no real value leaked.
"""

import csv
import re
import sys
from pathlib import Path

MAX_ROWS = 5  # truncate the sample; the LLM only needs the shape, not the cohort

# Columns whose *values* are non-PII format markers and may be kept so the format is
# diagnosable. Matched case-insensitively against the (normalized) header.
STRUCTURAL_KEEP = (
    r"course", r"catalog", r"section", r"semester", r"\bterm\b", r"subject",
)
# Header patterns that identify the *type* of a scrubbed column, so we can replace with a
# representative placeholder that still shows the format without revealing data.
GRADE_HDR = (r"grade",)
GPA_HDR = (r"gpa", r"cumulative", r"\baverage\b")


def _matches(header: str, patterns) -> bool:
    h = header.strip().lower()
    return any(re.search(p, h) for p in patterns)


def classify(header: str) -> str:
    if _matches(header, STRUCTURAL_KEEP):
        return "keep"
    if _matches(header, GRADE_HDR):
        return "grade"
    if _matches(header, GPA_HDR):
        return "gpa"
    return "scrub"  # default: PII or unknown -> scrub (safe by default)


def obfuscate_value(kind: str, row_idx: int) -> str:
    """Return a synthetic placeholder. Identifier placeholders are derived from the ROW
    INDEX, never from the real value, so the mapping is non-reversible (no linkage)."""
    if kind == "grade":
        return "A"
    if kind == "gpa":
        return "0.00"
    # scrub: synthetic, same-shaped-ish, index-derived
    return f"redacted{row_idx:04d}"


def obfuscate(in_path: Path) -> Path:
    with in_path.open(newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise ValueError("empty file")

    headers = rows[0]
    kinds = [classify(h) for h in headers]
    data = rows[1 : 1 + MAX_ROWS]

    out_rows = [headers]
    for i, row in enumerate(data):
        out = []
        for j, cell in enumerate(row):
            if kinds[j] == "keep":
                out.append(cell)
            else:
                out.append(obfuscate_value(kinds[j], i))
        out_rows.append(out)

    out_path = in_path.with_suffix(".obfuscated.csv")
    with out_path.open("w", newline="") as fh:
        csv.writer(fh).writerows(out_rows)
    return out_path


def assert_no_leak(orig_path: Path, obf_path: Path) -> None:
    """Hard gate, two checks:

    1. Identifier / unknown ('scrub') columns — NetID, SSN, emails, any new column —
       must have NO original value surviving anywhere in the output.
    2. Grade / GPA columns must be COLLAPSED to a single constant placeholder, so no
       per-row signal remains (individual values are unrecoverable even if a placeholder
       happens to equal a real value, e.g. the grade 'A').
    """
    with orig_path.open(newline="") as fh:
        orig = list(csv.reader(fh))
    headers = orig[0]
    kinds = [classify(h) for h in headers]

    # Check 1: no identifier/unknown value may survive.
    sensitive = {
        cell.strip()
        for row in orig[1:]
        for j, cell in enumerate(row)
        if kinds[j] == "scrub" and cell.strip()
    }
    obf_text = obf_path.read_text()
    leaked = sorted(v for v in sensitive if v in obf_text)
    assert not leaked, f"PII LEAK (identifier/unknown columns): {leaked}"

    # Check 2: grade/GPA columns collapsed to a single constant.
    with obf_path.open(newline="") as fh:
        obf = list(csv.reader(fh))
    for j, kind in enumerate(kinds):
        if kind in ("grade", "gpa"):
            col = {row[j] for row in obf[1:] if j < len(row)}
            assert len(col) <= 1, f"column '{headers[j]}' not collapsed (per-row signal remains): {col}"


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    in_path = Path(sys.argv[1])
    out_path = obfuscate(in_path)
    assert_no_leak(in_path, out_path)
    print(f"wrote {out_path.name} (<= {MAX_ROWS} rows); no real grade/GPA/NetID/SSN leaked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
