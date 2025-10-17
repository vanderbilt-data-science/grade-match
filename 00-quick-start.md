# Grader Assignment System - Quick Start Guide for Claude Code

## What This Project Is

A replacement for a fragile Microsoft Access database used for assigning ~150 graduate students to grading positions each semester. The system needs to handle multi-user concurrent access and run an automated stable matching algorithm.

## Key Success Metric

**The Fall 2024 Recreation Test:** The system must match 80%+ of historical Fall 2024 assignments when given the same input data. If this test passes, the system works.

---

## Immediate Prerequisites (Before Writing Code)

### 1. Get Sample Data
Before starting implementation, request from the user:

- [ ] Fall 2024 historical data (for validation test)
  - Student list
  - Applications with course preferences
  - Course grades from OAS
  - Faculty rankings
  - **Actual assignments** (ground truth for testing)

- [ ] Sample Excel files from last cycle
  - Kuali student export format
  - Application export format
  - OAS grades export format
  - Faculty feedback form (blank and filled examples)

### 2. Clarify Requirements
Ask the user:

- [ ] How many concurrent users? (affects SQLite WAL tuning)
- [ ] Network deployment or local-only?
- [ ] Do they have the old Access database for migration?
- [ ] Any special matching rules not documented?
- [ ] Timeline - when is next hiring cycle?

---

## Implementation Order (Start Here)

### Week 1-2: Foundation

**Priority 1: Database & Models**
```bash
# Create project structure
mkdir -p grader-system/backend/{app/{models,schemas,api,services,utils},tests,alembic}
cd grader-system/backend

# Set up Python environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install fastapi sqlalchemy sqlite-utils pytest alembic openpyxl pandas

# Create database models (see 02-database-schema.md)
# Start with: Semesters, StudentBio, CourseDetails, Applications
```

**Priority 2: Critical Configuration**
```python
# app/database.py
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./grader_hiring.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={
        "check_same_thread": False,
        # CRITICAL: Enable WAL mode for concurrent access
        "isolation_level": None,
    }
)

# Enable WAL mode
with engine.connect() as conn:
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
```

**Priority 3: Basic API**
```python
# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Grader Assignment System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add routes
from app.api import students, courses, applications
app.include_router(students.router, prefix="/api/v1/students", tags=["students"])
app.include_router(courses.router, prefix="/api/v1/courses", tags=["courses"])
app.include_router(applications.router, prefix="/api/v1/applications", tags=["applications"])
```

### Week 3-4: Excel Processing

**Most valuable feature first:** Excel imports enable actual usage.

```python
# app/services/excel.py
import openpyxl
import pandas as pd

def import_student_bio(file_path: str):
    """
    See 05-excel-specification.md for full implementation.
    Key: Handle real-world data quirks (extra spaces, case variations, etc.)
    """
    pass

def import_applications(file_path: str, semester: str):
    """Must validate course choices exist in database."""
    pass

def import_course_grades(file_path: str):
    """Handle grade normalization (A+, A, A- all valid)."""
    pass
```

**Test with real data immediately!**

### Week 5-6: Matching Algorithm

**This is the core. Get it right.**

```python
# app/services/matching.py

def run_stable_matching(semester: str):
    """
    See 04-matching-algorithm.md for complete implementation.
    
    Critical points:
    1. Build preference lists correctly
    2. Apply hard constraints (do_not_hire, rank 3)
    3. Implement tiebreaking logic
    4. Verify stability
    5. Calculate metrics
    """
    
    # Step 1: Build preferences
    student_prefs = build_student_preferences(semester)
    faculty_prefs = build_faculty_preferences(semester)
    
    # Step 2: Apply constraints
    apply_constraints(student_prefs, faculty_prefs)
    
    # Step 3: Run Gale-Shapley
    matches = gale_shapley_algorithm(student_prefs, faculty_prefs)
    
    # Step 4: Verify
    is_stable = verify_stability(matches, student_prefs, faculty_prefs)
    
    # Step 5: Calculate metrics
    metrics = calculate_metrics(matches, student_prefs, faculty_prefs)
    
    return MatchingResults(
        assignments=matches,
        is_stable=is_stable,
        metrics=metrics
    )
```

**Test with Fall 2024 data as soon as this works!**

### Week 7-10: Frontend

Can use a simpler approach initially:

```typescript
// Simple React app with shadcn/ui
npx create-vite@latest frontend -- --template react-ts
cd frontend
npm install @tanstack/react-query axios
npx shadcn-ui@latest init

// Create basic pages:
// - Dashboard (stats overview)
// - Students (table with import button)
// - Applications (table with import button)
// - Matching (wizard: prepare → run → review)
```

Start with **read-only views** of data, then add editing later.

---

## Critical Implementation Notes

### 1. SQLite WAL Mode Is Essential

```python
# This MUST be done on every connection
conn.execute("PRAGMA journal_mode=WAL")
```

Without WAL mode, concurrent access will fail. Test this early with two users simultaneously.

### 2. Matching Algorithm Testing

Don't trust the algorithm until:
- [ ] Simple 2x2 test passes
- [ ] Constraint tests all pass
- [ ] **Fall 2024 test passes (80%+ match)**

If Fall 2024 test fails at 60%:
1. Check if data import was correct
2. Verify tiebreaking logic matches actual decision process
3. Look at discrepancies - is there a pattern?
4. Talk to Carter/Graham about manual override patterns

### 3. Excel Import Robustness

Real Excel files are messy:
- Extra spaces in cells
- Mixed case (VUNetIDs)
- Empty rows
- Extra columns
- Non-standard formats

**Always:**
```python
vunetid = str(data["VUNetID"]).strip().lower()
# Not just: vunetid = data["VUNetID"]
```

### 4. Error Messages Matter

Users aren't developers. Instead of:
```python
raise ValueError("Foreign key constraint failed")
```

Do:
```python
raise ValueError(f"Course {course_number} not found. Please add it to the course list first.")
```

---

## Testing Strategy (From Day 1)

### Write Tests As You Go

```python
# For every function, write a test
def test_build_student_preferences():
    # Create test data
    setup_test_students()
    setup_test_applications()
    
    # Run function
    prefs = build_student_preferences("F25")
    
    # Verify behavior
    assert "smithj1" in prefs
    assert prefs["smithj1"][0] == "2212"  # First choice first
```

### Critical Tests (Don't Skip!)

1. **Fall 2024 Recreation** - THE test
2. **Concurrent access** - Two users editing at once
3. **Import with errors** - Malformed Excel files
4. **Matching constraints** - do_not_hire, rank 3, capacity
5. **Stability verification** - No blocking pairs

### Run Tests Often

```bash
# After every feature
pytest

# Before every commit
pytest --cov=app --cov-report=term-missing

# Before showing to users
pytest tests/critical/
```

---

## Common Pitfalls (Learn From Others' Mistakes)

### ❌ Don't: Start with frontend
Frontend looks impressive but doesn't prove the system works.

### ✅ Do: Start with backend + Excel import
Enables immediate testing with real data.

---

### ❌ Don't: Skip WAL mode configuration
Your system will fail with concurrent users.

### ✅ Do: Configure WAL mode and test with multiple users

---

### ❌ Don't: Hardcode logic
```python
if student.vunetid == "smithj1":
    # Special case
```

### ✅ Do: Use configuration
```python
if student in get_previous_graders():
    score += PREVIOUS_GRADER_BONUS
```

---

### ❌ Don't: Trust the algorithm without Fall 2024 test
You'll ship a system that makes wrong assignments.

### ✅ Do: Run Fall 2024 test and achieve 80%+ match

---

### ❌ Don't: Ignore Excel import errors
Users will get frustrated.

### ✅ Do: Show clear errors with row numbers and suggestions

---

## When You Get Stuck

### Algorithm doesn't match Fall 2024?
1. Check data import (are grades correct?)
2. Review tiebreaker weights
3. Ask user about manual overrides in F24
4. Analyze discrepancies for patterns

### Concurrent access not working?
1. Verify WAL mode enabled
2. Check connection string
3. Test with `sqlite3` CLI
4. Consider increasing busy_timeout

### Excel import failing?
1. Print the actual cell values
2. Check for null/None values
3. Verify column names exactly match
4. Handle encoding issues (UTF-8)

### Performance issues?
1. Add database indexes
2. Use pagination
3. Batch operations
4. Profile with `cProfile`

---

## Definition of Done

### For Each Phase

**Phase 1 (Backend):**
- [ ] All models created
- [ ] All CRUD endpoints work
- [ ] Tests pass (90%+ coverage)
- [ ] Can create/read data via API

**Phase 2 (Excel):**
- [ ] All imports work with sample data
- [ ] Error handling is clear
- [ ] Can re-import without duplicates
- [ ] Tests pass

**Phase 3 (Matching):**
- [ ] Algorithm produces stable matchings
- [ ] All constraints enforced
- [ ] **Fall 2024 test passes (80%+ match)**
- [ ] Metrics are reasonable
- [ ] Tests pass

**Phase 4-5 (Frontend/Real-time):**
- [ ] All features accessible via UI
- [ ] Real-time updates work
- [ ] No data loss on concurrent edits
- [ ] E2E tests pass

**Phase 6 (Integration):**
- [ ] **Fall 2024 validation passes**
- [ ] Performance requirements met
- [ ] All tests pass
- [ ] Code review complete

**Phase 7 (Documentation):**
- [ ] User manual complete
- [ ] Installation tested on fresh machine
- [ ] Backup/restore tested
- [ ] API docs complete

**Phase 8 (Handoff):**
- [ ] Carter and Graham trained
- [ ] Parallel run successful
- [ ] Final approval obtained
- [ ] Old system archived

---

## Quick Reference: File Structure

```
grader-system/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app
│   │   ├── database.py          # Database config (WAL mode!)
│   │   ├── models/              # SQLAlchemy models
│   │   │   ├── __init__.py
│   │   │   ├── semester.py
│   │   │   ├── student.py
│   │   │   ├── course.py
│   │   │   └── ...
│   │   ├── schemas/             # Pydantic schemas
│   │   │   ├── __init__.py
│   │   │   ├── student.py
│   │   │   └── ...
│   │   ├── api/                 # API routes
│   │   │   ├── __init__.py
│   │   │   ├── students.py
│   │   │   ├── courses.py
│   │   │   ├── applications.py
│   │   │   ├── matching.py
│   │   │   └── ...
│   │   ├── services/            # Business logic
│   │   │   ├── __init__.py
│   │   │   ├── matching.py      # THE matching algorithm
│   │   │   ├── excel.py         # Import/export
│   │   │   └── audit.py         # Audit logging
│   │   └── utils/
│   │       ├── __init__.py
│   │       └── validators.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py          # Test fixtures
│   │   ├── test_models.py
│   │   ├── test_matching.py
│   │   ├── test_excel.py
│   │   ├── integration/
│   │   │   └── test_workflows.py
│   │   ├── critical/
│   │   │   └── test_fall_2024.py  # THE important test
│   │   └── performance/
│   │       └── test_performance.py
│   ├── alembic/                 # Database migrations
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── lib/
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
├── docs/                        # Documentation
└── README.md
```

---

## First Day Checklist

- [ ] Read all 8 specification documents
- [ ] Request sample data from user
- [ ] Set up project structure
- [ ] Create virtual environment
- [ ] Install dependencies
- [ ] Create database models (Semesters, StudentBio, CourseDetails)
- [ ] Write basic tests
- [ ] Implement basic API endpoints
- [ ] Test with sample data
- [ ] Commit to Git

---

## Remember

1. **Fall 2024 test is THE test** - If it passes at 80%, you're good
2. **WAL mode is mandatory** - Without it, concurrent access fails
3. **Test with real data ASAP** - Sample data hides problems
4. **Error messages matter** - Users aren't developers
5. **Document as you go** - Future you will thank you

---

## Getting Help

If stuck, check:
1. Relevant specification document (01-08)
2. SQLite WAL mode documentation
3. FastAPI documentation
4. SQLAlchemy documentation

If really stuck, ask user:
- "Can I see the actual Fall 2024 data?"
- "How were manual overrides handled last year?"
- "What Excel format does Kuali actually export?"
- "Can Carter walk me through the matching process?"

---

## Success Looks Like

**Week 6:** Matching algorithm passes Fall 2024 test (80%+ match)
**Week 10:** UI is functional, users can import and run matching
**Week 13:** All tests pass, ready for production
**Week 15:** Carter and Graham using system successfully

**Good luck! You've got comprehensive specs - now execute systematically.**
