# Grader Assignment System - Testing Strategy

## Testing Philosophy

**Test-Driven Development (TDD) approach:**
1. Write test first (define expected behavior)
2. Write minimal code to pass test
3. Refactor while keeping tests green
4. Repeat

**Coverage targets:**
- Unit tests: 95%+ coverage of business logic
- Integration tests: All workflows covered
- E2E tests: Critical user paths covered
- Overall: 90%+ code coverage

---

## Testing Pyramid

```
         /\
        /  \    E2E Tests (5%)
       /____\   - Critical user flows
      /      \  - Full system integration
     /________\ 
    /          \  Integration Tests (15%)
   /____________\ - API workflows
  /              \ - Database operations
 /________________\
/                  \ Unit Tests (80%)
/____________________\ - Business logic
                       - Data validation
                       - Algorithm correctness
```

---

## Unit Tests

### Backend (Python + pytest)

#### Test Structure

```python
# tests/test_models.py
import pytest
from app.models import StudentBio, Application
from datetime import datetime

class TestStudentBio:
    """Test StudentBio model."""
    
    def test_create_student(self, db_session):
        """Test creating a new student record."""
        student = StudentBio(
            vunetid="smithj1",
            fname="John",
            lname="Smith",
            email_address="john.smith@vanderbilt.edu",
            graduation="S27",
            undergraduate=-1,
            graduate=0
        )
        db_session.add(student)
        db_session.commit()
        
        assert student.id is not None
        assert student.vunetid == "smithj1"
        assert student.current_applicant is True
    
    def test_vunetid_must_be_unique(self, db_session):
        """Test that VUNetID uniqueness is enforced."""
        student1 = StudentBio(vunetid="smithj1", fname="John", lname="Smith", 
                             email_address="john@vanderbilt.edu")
        db_session.add(student1)
        db_session.commit()
        
        student2 = StudentBio(vunetid="smithj1", fname="Jane", lname="Smith",
                             email_address="jane@vanderbilt.edu")
        db_session.add(student2)
        
        with pytest.raises(IntegrityError):
            db_session.commit()
    
    def test_do_not_hire_flag(self, db_session):
        """Test do_not_hire flag functionality."""
        student = StudentBio(
            vunetid="smithj1",
            fname="John",
            lname="Smith",
            email_address="john@vanderbilt.edu",
            do_not_hire=True
        )
        db_session.add(student)
        db_session.commit()
        
        retrieved = db_session.query(StudentBio).filter_by(vunetid="smithj1").first()
        assert retrieved.do_not_hire is True


# tests/test_schemas.py
from app.schemas import StudentCreate, ApplicationCreate
from pydantic import ValidationError

class TestSchemas:
    """Test Pydantic schema validation."""
    
    def test_student_create_valid(self):
        """Test valid student creation schema."""
        data = {
            "vunetid": "smithj1",
            "fname": "John",
            "lname": "Smith",
            "email_address": "john.smith@vanderbilt.edu",
            "graduation": "S27",
            "undergraduate": -1,
            "graduate": 0
        }
        student = StudentCreate(**data)
        assert student.vunetid == "smithj1"
    
    def test_student_create_invalid_email(self):
        """Test that invalid email is rejected."""
        data = {
            "vunetid": "smithj1",
            "fname": "John",
            "lname": "Smith",
            "email_address": "not-an-email",
            "graduation": "S27"
        }
        with pytest.raises(ValidationError):
            StudentCreate(**data)
    
    def test_application_requires_semester(self):
        """Test that application requires semester."""
        data = {
            "vunetid": "smithj1",
            "first_course_choice": "2212"
        }
        with pytest.raises(ValidationError):
            ApplicationCreate(**data)


# tests/test_matching.py
from app.services.matching import (
    build_student_preferences,
    build_faculty_preferences,
    run_stable_matching,
    verify_stability
)

class TestMatchingAlgorithm:
    """Test matching algorithm logic."""
    
    def test_build_student_preferences(self, db_session, sample_data):
        """Test student preference list generation."""
        prefs = build_student_preferences("F25")
        
        # Check structure
        assert isinstance(prefs, dict)
        assert "smithj1" in prefs
        assert isinstance(prefs["smithj1"], list)
        
        # Check ordering (1st choice should come first)
        app = get_application("smithj1", "F25")
        assert prefs["smithj1"][0] == app.first_course_choice
    
    def test_build_faculty_preferences(self, db_session, sample_data):
        """Test faculty preference list generation."""
        prefs = build_faculty_preferences("F25")
        
        # Check structure
        assert isinstance(prefs, dict)
        assert "2212" in prefs
        
        # Check ordering (rank 1 should come before rank 2)
        course_prefs = prefs["2212"]
        ranks = [get_faculty_rank("F25", "2212", s) for s in course_prefs]
        
        # All rank 1 should appear before any rank 2
        last_rank_1 = max([i for i, r in enumerate(ranks) if r == 1])
        first_rank_2 = min([i for i, r in enumerate(ranks) if r == 2])
        assert last_rank_1 < first_rank_2
    
    def test_simple_stable_matching(self, db_session):
        """Test basic 2x2 stable matching scenario."""
        # Setup: 2 students, 2 courses
        # Student A prefers Course 1 > Course 2
        # Student B prefers Course 2 > Course 1
        # Course 1 prefers Student A > Student B
        # Course 2 prefers Student B > Student A
        # Expected: A→1, B→2
        
        setup_simple_scenario(db_session)
        
        results = run_stable_matching("F25")
        
        assert results.assignments["studentA"] == "course1"
        assert results.assignments["studentB"] == "course2"
        assert results.is_stable is True
    
    def test_blocking_pair_detection(self, db_session):
        """Test that blocking pairs are detected."""
        # Setup scenario with blocking pair
        setup_blocking_pair_scenario(db_session)
        
        # Create unstable matching manually
        unstable_match = {
            "studentA": "course2",
            "studentB": "course1"
        }
        
        student_prefs = build_student_preferences("F25")
        faculty_prefs = build_faculty_preferences("F25")
        
        is_stable = verify_stability(unstable_match, student_prefs, faculty_prefs)
        assert is_stable is False
    
    def test_do_not_hire_constraint(self, db_session, sample_data):
        """Test that do_not_hire students are excluded."""
        # Mark student as do_not_hire
        student = get_student("smithj1")
        student.do_not_hire = True
        db_session.commit()
        
        results = run_stable_matching("F25")
        
        # Student should not be in any assignment
        assert "smithj1" not in results.assignments
    
    def test_faculty_rank_3_constraint(self, db_session, sample_data):
        """Test that rank 3 (not suitable) is respected."""
        # Set faculty rank to 3 for a student-course pair
        ranking = get_faculty_ranking("F25", "2212", "smithj1")
        ranking.faculty_rank = 3
        db_session.commit()
        
        results = run_stable_matching("F25")
        
        # Student should not be assigned to this course
        if "smithj1" in results.assignments:
            assert results.assignments["smithj1"] != "2212"
    
    def test_course_capacity_constraint(self, db_session, sample_data):
        """Test that course capacity is respected."""
        # Set course capacity to 1
        course = get_course("2212")
        course.target_hiring_number = 1
        db_session.commit()
        
        results = run_stable_matching("F25")
        
        # Count assignments to this course
        assignments_to_course = sum(
            1 for c in results.assignments.values() if c == "2212"
        )
        assert assignments_to_course <= 1
    
    def test_tiebreaking_logic(self, db_session, sample_data):
        """Tiebreaker when faculty ranks tie: grade, then GPA, then student preference.

        There is NO previous-grader factor — returning graders are placed via the
        REDCap pre-process and never reach the matcher (see 04-matching-algorithm.md).
        Mirrors the synthetic eve5-vs-bob2 case (test-data/synthetic-f24/scenario.md):
        both are faculty rank 1 for the same single-slot course; the higher grade+GPA wins.
        """
        # studentA: grade A in course1, 3.90 GPA, course1 is 1st choice
        # studentB: grade A- in course1, 3.80 GPA, course1 is 1st choice
        # course1 has one open slot; both are faculty rank 1.
        # Expected: studentA wins on grade (A > A-) and GPA (3.90 > 3.80).
        setup_tiebreaker_scenario(db_session)

        results = run_stable_matching("F25")

        assert results.assignments["studentA"] == "course1"
        assert results.assignments.get("studentB") != "course1"


# tests/test_excel.py
from app.services.excel import (
    import_student_bio,
    import_applications,
    export_faculty_feedback
)

class TestExcelProcessing:
    """Test Excel import/export functionality."""
    
    def test_import_student_bio(self, sample_excel_file):
        """Test importing student bio from Excel."""
        result = import_student_bio(sample_excel_file)
        
        assert result.imported > 0
        assert len(result.errors) == 0
        
        # Verify data was imported
        student = get_student_by_vunetid("smithj1")
        assert student is not None
        assert student.fname == "John"
    
    def test_import_handles_duplicates(self, sample_excel_file, db_session):
        """Test that re-importing updates existing records."""
        # First import
        result1 = import_student_bio(sample_excel_file)
        assert result1.imported > 0
        
        # Second import (should update, not duplicate)
        result2 = import_student_bio(sample_excel_file)
        assert result2.updated == result1.imported
        assert result2.imported == 0
    
    def test_import_validation_errors(self, invalid_excel_file):
        """Test that invalid data produces errors."""
        result = import_student_bio(invalid_excel_file)
        
        assert len(result.errors) > 0
        assert "Missing required field" in result.errors[0]
    
    def test_export_faculty_feedback(self, db_session, sample_data):
        """Test generating faculty feedback form."""
        filepath = export_faculty_feedback("F25", "2212")
        
        assert os.path.exists(filepath)
        
        # Load and verify Excel file
        wb = openpyxl.load_workbook(filepath)
        ws = wb.active
        
        # Check headers
        headers = [cell.value for cell in ws[1]]
        assert "VUNetID" in headers
        assert "Faculty Rank (1-3)" in headers
        
        # Check data
        assert ws.max_row > 1  # Has data rows
```

#### Fixtures

```python
# tests/conftest.py
import pytest
from app.database import Base, engine, SessionLocal
from app.models import *

@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database for each test."""
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    
    yield session
    
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_data(db_session):
    """Create sample data for testing."""
    # Create semester
    semester = Semesters(notation="F25", name="Fall 2025", sort_order=202503, is_active=True)
    db_session.add(semester)
    
    # Create students
    students = [
        StudentBio(vunetid="smithj1", fname="John", lname="Smith", 
                   email_address="john@vanderbilt.edu", graduation="S27",
                   undergraduate=-1, graduate=0),
        StudentBio(vunetid="doej2", fname="Jane", lname="Doe",
                   email_address="jane@vanderbilt.edu", graduation="F26",
                   undergraduate=0, graduate=-1)
    ]
    for student in students:
        db_session.add(student)
    
    # Create courses
    courses = [
        CourseDetails(course_number="2212", title="Discrete Mathematics", 
                      target_hiring_number=3),
        CourseDetails(course_number="3250", title="Algorithms", 
                      target_hiring_number=2)
    ]
    for course in courses:
        db_session.add(course)
    
    db_session.commit()
    
    return {
        "semester": semester,
        "students": students,
        "courses": courses
    }
```

### Frontend (Vitest + React Testing Library)

```typescript
// tests/components/StudentTable.test.tsx
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { StudentTable } from '@/components/StudentTable';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

describe('StudentTable', () => {
  let queryClient: QueryClient;
  
  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });
  });
  
  it('renders student list', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <StudentTable />
      </QueryClientProvider>
    );
    
    await waitFor(() => {
      expect(screen.getByText('John Smith')).toBeInTheDocument();
    });
  });
  
  it('handles search input', async () => {
    const user = userEvent.setup();
    
    render(
      <QueryClientProvider client={queryClient}>
        <StudentTable />
      </QueryClientProvider>
    );
    
    const searchInput = screen.getByPlaceholderText('Search students...');
    await user.type(searchInput, 'Smith');
    
    await waitFor(() => {
      expect(screen.getByText('John Smith')).toBeInTheDocument();
      expect(screen.queryByText('Jane Doe')).not.toBeInTheDocument();
    });
  });
  
  it('opens edit modal on row click', async () => {
    const user = userEvent.setup();
    
    render(
      <QueryClientProvider client={queryClient}>
        <StudentTable />
      </QueryClientProvider>
    );
    
    const row = await screen.findByText('John Smith');
    await user.click(row);
    
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByLabelText('First Name')).toHaveValue('John');
  });
});


// tests/pages/Matching.test.tsx
import { render, screen, waitFor } from '@testing-library/react';
import { MatchingPage } from '@/pages/Matching';

describe('MatchingPage', () => {
  it('displays matching workflow steps', () => {
    render(<MatchingPage />);
    
    expect(screen.getByText('Prepare Worksheet')).toBeInTheDocument();
    expect(screen.getByText('Run Matching')).toBeInTheDocument();
    expect(screen.getByText('Review Results')).toBeInTheDocument();
  });
  
  it('runs matching algorithm', async () => {
    const user = userEvent.setup();
    
    render(<MatchingPage />);
    
    // Click run matching button
    const runButton = screen.getByText('Run Matching Algorithm');
    await user.click(runButton);
    
    // Wait for results
    await waitFor(() => {
      expect(screen.getByText(/Matching Complete/i)).toBeInTheDocument();
    }, { timeout: 10000 });
    
    // Check metrics are displayed
    expect(screen.getByText(/Student Satisfaction/i)).toBeInTheDocument();
    expect(screen.getByText(/Faculty Satisfaction/i)).toBeInTheDocument();
  });
});
```

---

## Integration Tests

### API Workflow Tests

```python
# tests/integration/test_import_workflow.py
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestImportWorkflow:
    """Test complete import workflows."""
    
    def test_complete_import_cycle(self):
        """Test importing all data types in sequence."""
        # 1. Import students
        with open("tests/fixtures/students.xlsx", "rb") as f:
            response = client.post(
                "/api/v1/students/import",
                files={"file": ("students.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
            )
        assert response.status_code == 200
        assert response.json()["data"]["imported"] > 0
        
        # 2. Import applications
        with open("tests/fixtures/applications.xlsx", "rb") as f:
            response = client.post(
                "/api/v1/applications/import",
                files={"file": ("applications.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                data={"semester": "F25"}
            )
        assert response.status_code == 200
        
        # 3. Import grades
        with open("tests/fixtures/grades.xlsx", "rb") as f:
            response = client.post(
                "/api/v1/grades/import",
                files={"file": ("grades.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
            )
        assert response.status_code == 200
        
        # 4. Verify data integrity
        response = client.get("/api/v1/students")
        assert len(response.json()["data"]) > 0
        
        response = client.get("/api/v1/applications?semester=F25")
        assert len(response.json()["data"]) > 0


# tests/integration/test_matching_workflow.py
class TestMatchingWorkflow:
    """Test complete matching workflow."""
    
    def test_end_to_end_matching(self, populated_database):
        """Test full matching process from start to finish."""
        # 1. Prepare worksheet
        response = client.post("/api/v1/matching/prepare-worksheet", json={"semester": "F25"})
        assert response.status_code == 200
        assert response.json()["data"]["combinations_created"] > 0
        
        # 2. Run matching
        response = client.post("/api/v1/matching/run", json={
            "semester": "F25",
            "algorithm": "gale-shapley"
        })
        assert response.status_code == 200
        results = response.json()["data"]
        
        assert results["matched_positions"] > 0
        assert results["is_stable"] is True
        assert 0.0 <= results["student_satisfaction"] <= 1.0
        
        # 3. Verify assignments
        response = client.get("/api/v1/matching/results?semester=F25")
        assignments = response.json()["data"]["assignments"]
        assert len(assignments) == results["matched_positions"]
        
        # 4. Manual override
        response = client.post("/api/v1/matching/manual-assignment", json={
            "semester": "F25",
            "vunetid": "smithj1",
            "course_number": "3250",
            "reason": "Faculty request"
        })
        assert response.status_code == 200
        
        # 5. Finalize
        response = client.post("/api/v1/matching/finalize", json={"semester": "F25"})
        assert response.status_code == 200
        
        # 6. Export results
        response = client.get("/api/v1/reports/export-matching?semester=F25&format=xlsx")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
```

---

## End-to-End Tests (Playwright)

```typescript
// tests/e2e/matching.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Complete Matching Workflow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('http://localhost:3000');
  });
  
  test('complete matching process', async ({ page }) => {
    // 1. Navigate to import page
    await page.click('text=Import Data');
    
    // 2. Import students
    await page.click('text=Import Students');
    const [fileChooser] = await Promise.all([
      page.waitForEvent('filechooser'),
      page.click('button:has-text("Choose File")')
    ]);
    await fileChooser.setFiles('tests/fixtures/students.xlsx');
    await page.click('button:has-text("Import")');
    
    // Wait for success message
    await expect(page.locator('text=Import successful')).toBeVisible();
    
    // 3. Import applications
    await page.click('text=Import Applications');
    const [fileChooser2] = await Promise.all([
      page.waitForEvent('filechooser'),
      page.click('button:has-text("Choose File")')
    ]);
    await fileChooser2.setFiles('tests/fixtures/applications.xlsx');
    await page.selectOption('select[name="semester"]', 'F25');
    await page.click('button:has-text("Import")');
    await expect(page.locator('text=Import successful')).toBeVisible();
    
    // 4. Navigate to matching page
    await page.click('text=Matching');
    
    // 5. Prepare worksheet
    await page.click('button:has-text("Prepare Worksheet")');
    await expect(page.locator('text=Worksheet prepared')).toBeVisible({ timeout: 30000 });
    
    // 6. Run matching
    await page.click('button:has-text("Run Matching Algorithm")');
    await expect(page.locator('text=Matching Complete')).toBeVisible({ timeout: 30000 });
    
    // 7. Verify results displayed
    await expect(page.locator('text=Student Satisfaction')).toBeVisible();
    await expect(page.locator('text=Faculty Satisfaction')).toBeVisible();
    
    // 8. Check assignment table
    const table = page.locator('table');
    await expect(table).toBeVisible();
    const rows = await table.locator('tbody tr').count();
    expect(rows).toBeGreaterThan(0);
    
    // 9. Manual override
    await page.click('tbody tr:first-child');
    await page.click('button:has-text("Change Assignment")');
    await page.selectOption('select[name="course"]', '3250');
    await page.fill('textarea[name="reason"]', 'Testing manual override');
    await page.click('button:has-text("Save")');
    
    // 10. Finalize
    await page.click('button:has-text("Finalize Assignments")');
    await expect(page.locator('text=Assignments finalized')).toBeVisible();
    
    // 11. Export results
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.click('button:has-text("Export Results")')
    ]);
    expect(download.suggestedFilename()).toContain('matching_results');
  });
});
```

---

## Critical Test: Fall 2024 Coverage

**This is the most important test. If this passes, the system works.**

Per Oct 6 working session, the historical pain isn't who got which course — it's students *falling through the cracks*. The pass/fail bar is **coverage**: every student who was placed in F24 must be placed somewhere qualifying when we replay F24 inputs. Assignment-identity match is reported as a **diagnostic**, not a gate.

```python
# tests/critical/test_fall_2024_coverage.py
import pytest

class TestFall2024Coverage:
    """
    Replay Fall 2024 inputs through the new system.
    PASS: every student who was placed in F24 gets placed somewhere qualifying.
    """

    @pytest.fixture(scope="class")
    def fall_2024_data(self, db_session):
        """Load all Fall 2024 historical data."""
        import_fall_2024_students(db_session)
        import_fall_2024_applications(db_session)
        import_fall_2024_grades(db_session)
        import_fall_2024_faculty_rankings(db_session)
        import_fall_2024_returning_graders(db_session)  # REDCap pre-process

        yield

        cleanup_fall_2024_data(db_session)

    def test_coverage(self, db_session, fall_2024_data):
        """
        PASS CRITERION: every student placed in F24 gets placed somewhere qualifying.
        """
        actual_assignments = load_actual_fall_2024_assignments()

        # Run the full pipeline: REDCap returning graders are placed first,
        # then faculty-proposing Gale-Shapley on the open slot pool.
        place_returning_graders_from_redcap("F24")
        results = run_stable_matching("F24")
        predicted_placed = set(results.assignments.keys())
        actual_placed = set(actual_assignments.keys())

        missed = sorted(actual_placed - predicted_placed)

        # Diagnostic only — NOT a gate
        identity_matches = sum(
            1 for s, c in actual_assignments.items()
            if results.assignments.get(s) == c
        )
        identity_rate = identity_matches / len(actual_assignments) if actual_assignments else 0.0

        print(f"\n=== Fall 2024 Coverage Test ===")
        print(f"Historically placed: {len(actual_placed)}")
        print(f"Placed by new system: {len(predicted_placed & actual_placed)}")
        print(f"MISSED (would fall through cracks): {len(missed)}")
        print(f"Diagnostic — identity-match rate: {identity_rate:.1%}")
        if missed:
            print(f"First 10 missed: {missed[:10]}")
            for s in missed[:10]:
                print(f"  {s}: applied to {get_application_choices('F24', s)}, "
                      f"rankings = {get_rankings_for_student('F24', s)}")

        assert not missed, (
            f"{len(missed)} F24-placed students were not placed by the new system. "
            f"This is the failure mode the system exists to prevent."
        )
    
    def test_matching_metrics(self, db_session, fall_2024_data):
        """Verify matching produces reasonable metrics."""
        results = run_stable_matching("F24")
        
        # Student satisfaction should be decent
        assert results.student_satisfaction >= 0.70, "Student satisfaction too low"
        
        # Faculty satisfaction should be decent
        assert results.faculty_satisfaction >= 0.75, "Faculty satisfaction too low"
        
        # Should be stable
        assert results.is_stable, "Matching is not stable"
        
        # Most students should get first or second choice
        first_or_second = (
            results.choice_distribution.get(1, 0) +
            results.choice_distribution.get(2, 0)
        )
        total = sum(results.choice_distribution.values())
        assert (first_or_second / total) >= 0.60, "Too few first/second choice assignments"

    def test_decline_rematch_coverage(self, db_session, fall_2024_data):
        """
        FLAGSHIP coverage test: after offers are declined, the re-match loop must backfill
        the re-opened slots so no remaining qualified applicant falls through. This is the
        exact failure mode the whole system exists to prevent (declines were handled by
        hand in the legacy process and students slipped through).

        Driven by the synthetic fixture's Round 2
        (test-data/synthetic-f24/declines.csv -> ground-truth-declines.csv: bob2 declines
        3250, henry8 backfills). Wire to real F24 declines when that data lands.
        """
        place_returning_graders_from_redcap("F24")
        run_stable_matching("F24")

        declines = load_declines("F24")                 # e.g. [("bob2", "3250")]
        results = rematch_on_declines("F24", declines)

        expected_placed = set(load_decline_ground_truth("F24").keys())
        predicted_placed = set(results.assignments.keys()) | returning_grader_ids("F24")

        missed = sorted(expected_placed - predicted_placed)
        assert not missed, (
            f"{len(missed)} students fell through after declines: {missed}. "
            f"The re-match loop did not backfill the re-opened slot(s)."
        )
```

---

## Performance Tests

```python
# tests/performance/test_performance.py
import time
import pytest

class TestPerformance:
    """Verify performance requirements."""
    
    def test_import_speed(self, large_excel_file):
        """Test import completes within time limit."""
        # Target: 150 applications in <10 seconds
        start = time.time()
        
        result = import_applications(large_excel_file, "F25")
        
        duration = time.time() - start
        
        assert result.imported >= 150
        assert duration < 10.0, f"Import took {duration:.2f}s, expected <10s"
    
    def test_matching_speed(self, db_session, large_dataset):
        """Test matching completes within time limit."""
        # Target: <5 seconds for 150 students, 15 courses
        start = time.time()
        
        results = run_stable_matching("F25")
        
        duration = time.time() - start
        
        assert duration < 5.0, f"Matching took {duration:.2f}s, expected <5s"
    
    def test_query_performance(self, db_session, large_dataset):
        """Test database queries are fast."""
        # Target: <500ms for common queries
        
        # Test student list query
        start = time.time()
        students = client.get("/api/v1/students?page_size=50").json()
        assert time.time() - start < 0.5
        
        # Test application query
        start = time.time()
        apps = client.get("/api/v1/applications?semester=F25").json()
        assert time.time() - start < 0.5
        
        # Test matching results query
        start = time.time()
        results = client.get("/api/v1/matching/results?semester=F25").json()
        assert time.time() - start < 0.5
```

---

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_matching.py

# Run specific test
pytest tests/test_matching.py::TestMatchingAlgorithm::test_simple_stable_matching

# Run only critical tests
pytest tests/critical/

# Run performance tests
pytest tests/performance/

# Frontend tests
npm test

# E2E tests
npm run test:e2e
```

---

## Subagent-Driven Test Runs

Per Oct 6 working session, Claude Code subagents are used during development to run targeted test suites in parallel — not just to write code. Useful subagent patterns for this project:

- **FERPA compliance subagent** — given a diff, checks that no real PII leaves the secure zone and that audit-log entries are emitted for every PII touch. Runs against staged changes before commit.
- **Coverage-test subagent** — runs only `tests/critical/test_fall_2024_coverage.py`, reports the missed-students list, and proposes algorithm tweaks. Cheaper to iterate against than the full suite.
- **Importer-drift subagent** — given an obfuscated sample from the unsecure zone (see `07-ferpa-security.md`), drafts a candidate next-year importer for human review.

These are operated as Claude Code agents (`Agent` tool) from the developer's main session; they do not run in CI. CI runs the full pytest suite below.

## Continuous Integration

```yaml
# .github/workflows/tests.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v2
      
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov
      
      - name: Run tests
        run: pytest --cov=app --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```
