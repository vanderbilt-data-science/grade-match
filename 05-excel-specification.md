# Grader Assignment System - Data Import/Export Specification

## Overview

The system imports data from Excel (Kuali for new applicants, OAS for grades) and from **REDCap** (for returning graders and for offer/accept/decline workflow). All Excel processing uses `openpyxl`. REDCap data is fetched via the REDCap API or imported from REDCap CSV exports.

## Versioned Importers (per Oct 6 decision)

Source-system formats drift year over year — OAS shipped a different shape one year and broke ingestion. The fix is **per-year versioned importers**:

- Each importer module is namespaced by year: `app/services/imports/oas_2025.py`, `oas_2026.py`, etc.
- A **schema-validation gate** runs first on every uploaded file (column presence, types, row-shape). If validation fails, the file is **not** parsed by production code.
- When schema drifts, build a new year's importer rather than mutating the prior year's. Old years stay runnable for replay (e.g., the Fall 2024 coverage test).
- Active importer is selected by config: `active_importers = {"oas": "oas_2025", "kuali": "kuali_2025", ...}`

This pattern interacts with the **secure/unsecure two-zone** ingestion architecture documented in `07-ferpa-security.md` — when validation fails, a sanitized sample is sent to a non-FERPA Claude to propose the next year's importer; the proposed code is then run only in the secure zone on real data.

## Course-Number Normalization (canonical format)

The **canonical stored** `course_number` is the **bare digit form** (e.g. `2212`, `3250`),
matching `02-database-schema.md` and every example below. Source exports vary ("CS 2212",
"CS2212", "2212"), so **every importer must normalize course numbers to the canonical form
on the way in** — otherwise grades/applications/rankings silently fail to join to courses
and students look unqualified (the exact fall-through the Fall 2024 coverage test exists to
catch). Apply `normalize_course_number()` to every course field in every importer:

```python
import re

def normalize_course_number(raw) -> str:
    """Canonicalize a course number to its bare digit form, e.g. 'CS 2212' -> '2212'.

    Strips a leading subject prefix and surrounding whitespace. If a program ever needs
    cross-subject courses, widen this rule deliberately — do not let raw source strings
    reach a join key.
    """
    s = str(raw).strip().upper()
    m = re.search(r"\d{3,}[A-Z0-9]*$", s)   # trailing course code (e.g. 2212, 389101F25)
    return m.group(0) if m else s
```

Test fixtures must store the same canonical (bare) form. See `test-data/synthetic-f24/`.

---

## 1. Returning Grader Import (REDCap)

### Source

REDCap project capturing prior-year graders who have signed up to return. This runs **before** the new-applicant matcher (see `04-matching-algorithm.md`).

### Expected Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| vunetid | string | Yes | Student identifier |
| returning_for_semester | string | Yes | e.g. "F25" |
| prior_course_number | string | Yes | Course they previously graded |
| willing_to_return_same_course | boolean | Yes | If false, treat as new applicant |
| confirmed_by_faculty | boolean | Yes | Faculty agreed to take them back |

### Import Logic

```python
def import_returning_graders(redcap_csv: str, semester: str) -> ImportResult:
    """
    Import returning-grader confirmations from REDCap.
    Successful returns:
      - Create a FinalAssignment for (vunetid, prior_course_number) directly.
      - Decrement target_hiring_number for that course by 1 in the open-slot pool.
    Returns: ImportResult including the slot-pool delta per course.
    """
    ...
```

### Offer / Accept / Decline (REDCap)

After matching, offers are pushed back into REDCap. Responses flow back in:

| Field | Values |
|-------|--------|
| offer_status | `pending` / `accepted` / `declined` |
| decline_reason | free text (optional) |

Declines trigger the re-match loop documented in `04-matching-algorithm.md`.

---

## 2. Student Bio Import (Kuali Export)

### Source
Application system (Kuali) export of student applicants.

### Expected Format

**Sheet name:** "Sheet1" or "Students"

| Column Name | Type | Required | Description |
|-------------|------|----------|-------------|
| VUNetID | string | Yes | Unique student identifier |
| EmplID | string | No | Employee ID (optional) |
| First Name | string | Yes | Student's first name |
| Last Name | string | Yes | Student's last name |
| Preferred Name | string | No | Alias/nickname |
| Email | string | Yes | Email address |
| Graduation | string | Yes | Expected graduation (e.g., "S27") |
| Undergraduate | string | Yes | "Yes" or "No" |
| Graduate | string | Yes | "Yes" or "No" |

**Example:**
```
| VUNetID  | EmplID   | First Name | Last Name | Email                          | Graduation | Undergraduate | Graduate |
|----------|----------|------------|-----------|--------------------------------|------------|---------------|----------|
| smithj1  | 12345678 | John       | Smith     | john.smith@vanderbilt.edu      | S27        | Yes           | No       |
| doej2    | 87654321 | Jane       | Doe       | jane.doe@vanderbilt.edu        | F26        | No            | Yes      |
```

### Import Logic

```python
def import_student_bio(file_path: str) -> ImportResult:
    """
    Import student biographical data from Excel.
    
    Returns:
        ImportResult with counts of imported, updated, and errors
    """
    wb = openpyxl.load_workbook(file_path)
    ws = wb.active
    
    # Find header row (usually row 1)
    headers = [cell.value for cell in ws[1]]
    
    imported = 0
    updated = 0
    errors = []
    
    for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            # Map row to dict
            data = dict(zip(headers, row))
            
            # Normalize and validate
            vunetid = str(data["VUNetID"]).strip().lower()
            email = str(data["Email"]).strip().lower()
            
            if not vunetid or not email:
                errors.append(f"Row {idx}: Missing VUNetID or Email")
                continue
            
            # Check if student exists
            student = get_student_by_vunetid(vunetid)
            
            if student:
                # Update existing
                update_student(vunetid, {
                    "fname": data["First Name"],
                    "lname": data["Last Name"],
                    "alias": data.get("Preferred Name"),
                    "email_address": email,
                    "graduation": data["Graduation"],
                    "undergraduate": -1 if data["Undergraduate"] == "Yes" else 0,
                    "graduate": -1 if data["Graduate"] == "Yes" else 0,
                    "current_applicant": True
                })
                updated += 1
            else:
                # Create new
                create_student({
                    "vunetid": vunetid,
                    "emplid": data.get("EmplID"),
                    "fname": data["First Name"],
                    "lname": data["Last Name"],
                    "alias": data.get("Preferred Name"),
                    "email_address": email,
                    "graduation": data["Graduation"],
                    "undergraduate": -1 if data["Undergraduate"] == "Yes" else 0,
                    "graduate": -1 if data["Graduate"] == "Yes" else 0,
                    "current_applicant": True
                })
                imported += 1
                
        except Exception as e:
            errors.append(f"Row {idx}: {str(e)}")
            continue
    
    return ImportResult(imported=imported, updated=updated, errors=errors)
```

---

## 3. Applications Import (Kuali Export)

### Source
Student course preference selections from application form.

### Expected Format

**Sheet name:** "Applications"

| Column Name | Type | Required | Description |
|-------------|------|----------|-------------|
| VUNetID | string | Yes | Student identifier |
| Semester | string | Yes | Semester notation (e.g., "F25") |
| 1st Choice | string | No | Course number |
| 2nd Choice | string | No | Course number |
| 3rd Choice | string | No | Course number |
| 4th Choice | string | No | Course number |
| 5th Choice | string | No | Course number |
| Notes | string | No | Additional notes |
| Application Date | date | No | When application submitted |

**Example:**
```
| VUNetID | Semester | 1st Choice | 2nd Choice | 3rd Choice | 4th Choice | 5th Choice | Notes                  |
|---------|----------|------------|------------|------------|------------|------------|------------------------|
| smithj1 | F25      | 2212       | 3250       | 3251       |            |            | Prefers morning times  |
| doej2   | F25      | 3250       | 2212       |            |            |            |                        |
```

### Import Logic

```python
def import_applications(file_path: str, semester: str) -> ImportResult:
    """
    Import student applications for a specific semester.
    """
    wb = openpyxl.load_workbook(file_path)
    ws = wb.active
    
    headers = [cell.value for cell in ws[1]]
    
    imported = 0
    updated = 0
    errors = []
    
    for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            data = dict(zip(headers, row))
            vunetid = str(data["VUNetID"]).strip().lower()
            
            # Validate student exists
            if not student_exists(vunetid):
                errors.append(f"Row {idx}: Student {vunetid} not found in database")
                continue
            
            # Check for existing application
            existing = get_application(vunetid, semester)
            
            def _norm_choice(v):
                return normalize_course_number(v) if v not in (None, "") else None

            app_data = {
                "vunetid": vunetid,
                "semester": semester,
                "first_course_choice": _norm_choice(data.get("1st Choice")),
                "second_course_choice": _norm_choice(data.get("2nd Choice")),
                "third_course_choice": _norm_choice(data.get("3rd Choice")),
                "fourth_course_choice": _norm_choice(data.get("4th Choice")),
                "fifth_course_choice": _norm_choice(data.get("5th Choice")),
                "notes": data.get("Notes"),
                "application_date": data.get("Application Date", datetime.now())
            }
            
            if existing:
                update_application(existing.id, app_data)
                updated += 1
            else:
                create_application(app_data)
                imported += 1
                
        except Exception as e:
            errors.append(f"Row {idx}: {str(e)}")
    
    return ImportResult(imported=imported, updated=updated, errors=errors)
```

---

## 4. Course Grades Import (OAS Export)

### Source
Office of Academic Services (OAS) grade export. Per the working sessions, Carter asks OAS
for "their grades in any computer science class, and their overall GPAs" — OAS dumps the
per-course grades **and** each student's overall GPA together in one export. The overall
GPA is the highest-weighted term in the matching tiebreaker (`04-matching-algorithm.md`),
so this importer is the system's source of `overall_gpa`. There is no other GPA source.

### Expected Format

**Sheet name:** "Grades"

| Column Name | Type | Required | Description |
|-------------|------|----------|-------------|
| VUNetID | string | Yes | Student identifier |
| Course | string | Yes | Course number (bare, e.g. "2212" — normalize any source prefix; see Course-Number Normalization below) |
| Section | string | No | Section number |
| Semester | string | Yes | When course taken (e.g., "F24") |
| Grade | string | Yes | Letter grade (A+, A, A-, B+, etc.) |
| Overall GPA | number | No | Student's cumulative GPA; repeats per student row. Upserted onto `student_bio.overall_gpa`. |

**Example:**
```
| VUNetID | Course | Section | Semester | Grade |
|---------|--------|---------|----------|-------|
| smithj1 | 2212   | 01      | F24      | A     |
| smithj1 | 3250   | 02      | F24      | A-    |
| doej2   | 2212   | 01      | S24      | B+    |
```

### Import Logic

```python
def import_course_grades(file_path: str) -> ImportResult:
    """
    Import course grades from OAS export.
    Handles duplicates by updating existing records.
    """
    wb = openpyxl.load_workbook(file_path)
    ws = wb.active
    
    headers = [cell.value for cell in ws[1]]
    imported = 0
    updated = 0
    errors = []
    
    for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            data = dict(zip(headers, row))
            
            vunetid = str(data["VUNetID"]).strip().lower()
            course = normalize_course_number(data["Course"])  # canonical bare form
            section = str(data.get("Section", "")).strip()
            semester = str(data["Semester"]).strip()
            grade = str(data["Grade"]).strip()

            # OAS dumps overall GPA alongside per-course grades; upsert it onto the
            # student record (repeats per row — last non-null wins).
            overall_gpa = data.get("Overall GPA")
            if overall_gpa not in (None, ""):
                update_student_gpa(vunetid, float(overall_gpa))

            # Check if grade record exists
            existing = get_grade_record(vunetid, course, section, semester)
            
            grade_data = {
                "vunetid": vunetid,
                "course_number": course,
                "section": section,
                "semester": semester,
                "grade": grade
            }
            
            if existing:
                update_grade_record(existing.id, grade_data)
                updated += 1
            else:
                create_grade_record(grade_data)
                imported += 1
                
        except Exception as e:
            errors.append(f"Row {idx}: {str(e)}")
    
    return ImportResult(imported=imported, updated=updated, errors=errors)
```

---

## 5. Faculty Rankings Import

### Source
Faculty rankings can arrive via **either**:
- **Excel** — completed feedback forms returned after the review period (current default), or
- **In-app UI** — faculty click ranks directly in the system (planned post-MVP direction per Sep 5 pt 2). The UI writes the same rows to the same `FacultyRanking` table; downstream matching code doesn't care which path was used.

The Excel import below remains the system of record for MVP.

### Expected Format

**Sheet name:** "Rankings"

| Column Name | Type | Required | Description |
|-------------|------|----------|-------------|
| VUNetID | string | Yes | Student identifier |
| Student Name | string | No | For reference only |
| Course Number | string | Yes | Course being ranked for |
| Faculty Rank | integer | Yes | 1, 2, or 3 |
| Student Preference | integer | No | Which choice (1-5) |
| Notes | string | No | Faculty comments |

**Example:**
```
| VUNetID | Student Name | Course Number | Faculty Rank | Student Preference | Notes                        |
|---------|--------------|---------------|--------------|-------------------|------------------------------|
| smithj1 | John Smith   | 2212          | 1            | 1                 | Excellent student            |
| doej2   | Jane Doe     | 2212          | 2            | 2                 | Good but quiet in class      |
| brownk3 | Kevin Brown  | 2212          | 3            | 1                 | Struggled with material      |
```

### Import Logic

```python
def import_faculty_rankings(file_path: str, semester: str) -> ImportResult:
    """
    Import faculty rankings from completed feedback forms.
    """
    wb = openpyxl.load_workbook(file_path)
    ws = wb.active
    
    headers = [cell.value for cell in ws[1]]
    imported = 0
    updated = 0
    errors = []
    
    for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        try:
            data = dict(zip(headers, row))
            
            vunetid = str(data["VUNetID"]).strip().lower()
            course = normalize_course_number(data["Course Number"])  # canonical bare form
            faculty_rank = int(data["Faculty Rank"])
            
            # Validate rank
            if faculty_rank not in [1, 2, 3]:
                errors.append(f"Row {idx}: Invalid faculty rank {faculty_rank}")
                continue
            
            # Check if ranking exists
            existing = get_faculty_ranking(semester, course, vunetid)
            
            ranking_data = {
                "semester": semester,
                "course_number": course,
                "vunetid": vunetid,
                "faculty_rank": faculty_rank,
                "student_preference": data.get("Student Preference"),
                "notes": data.get("Notes")
            }
            
            if existing:
                update_faculty_ranking(existing.id, ranking_data)
                updated += 1
            else:
                create_faculty_ranking(ranking_data)
                imported += 1
                
        except Exception as e:
            errors.append(f"Row {idx}: {str(e)}")
    
    return ImportResult(imported=imported, updated=updated, errors=errors)
```

---

## 6. Faculty Feedback Form Export

### Purpose
Generate Excel file for each course with list of applicants for faculty to rank.

### Format

**Filename:** `{course_number}_F25_feedback.xlsx`

**Sheet name:** Course number (e.g., "2212")

| Column | Content |
|--------|---------|
| A | VUNetID |
| B | Student Name |
| C | Preference (which choice this course was) |
| D | Grade in Course |
| E | Overall GPA |
| F | Previous Grader? |
| G | **Faculty Rank** (blank for faculty to fill) |
| H | **Notes** (blank for faculty to fill) |

**Styling:**
- Header row: Bold, light blue background
- Columns G-H (for faculty input): Light yellow background
- Alternating row colors for readability

### Export Logic

```python
def export_faculty_feedback_form(semester: str, course_number: str) -> str:
    """
    Generate faculty feedback form for a specific course.
    
    Returns:
        Path to generated Excel file
    """
    from openpyxl.styles import Font, PatternFill, Alignment
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = course_number
    
    # Header row
    headers = [
        "VUNetID", "Student Name", "Preference", "Grade in Course",
        "Overall GPA", "Previous Grader?", "Faculty Rank (1-3)", "Notes"
    ]
    ws.append(headers)
    
    # Style header
    header_fill = PatternFill(start_color="ADD8E6", end_color="ADD8E6", fill_type="solid")
    header_font = Font(bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    
    # Get applicants for this course
    applicants = get_applicants_for_course(semester, course_number)
    
    # Fill data
    input_fill = PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid")
    
    for student in applicants:
        row_data = [
            student.vunetid,
            f"{student.fname} {student.lname}",
            get_student_preference(student.vunetid, course_number, semester),
            get_course_grade(student.vunetid, course_number),
            get_overall_gpa(student.vunetid),
            "Yes" if student.previous_grader else "No",
            "",  # Faculty rank - to be filled
            ""   # Notes - to be filled
        ]
        ws.append(row_data)
        
        # Highlight input columns
        row_num = ws.max_row
        ws[f"G{row_num}"].fill = input_fill
        ws[f"H{row_num}"].fill = input_fill
    
    # Adjust column widths
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 15
    ws.column_dimensions["E"].width = 12
    ws.column_dimensions["F"].width = 18
    ws.column_dimensions["G"].width = 18
    ws.column_dimensions["H"].width = 30
    
    # Save
    output_path = f"exports/{course_number}_{semester}_feedback.xlsx"
    wb.save(output_path)
    
    return output_path
```

---

## 7. Matching Results Export

### Purpose
Export final matching results for review and record-keeping.

### Format

**Filename:** `matching_results_{semester}.xlsx`

**Sheet 1: "Summary"**
- Total positions
- Matched positions
- Unmatched positions
- Student satisfaction score
- Faculty satisfaction score
- Choice distribution chart

**Sheet 2: "Assignments"**

| Column | Content |
|--------|---------|
| A | Course Number |
| B | Course Title |
| C | VUNetID |
| D | Student Name |
| E | Student Email |
| F | Student Preference (1-5) |
| G | Faculty Rank (1-3) |
| H | Course Grade |
| I | Assignment Type (automatic/manual) |
| J | Notes |

**Sheet 3: "Unmatched Students"**
List of students who didn't receive assignment with their application details.

**Sheet 4: "Unfilled Positions"**
List of courses that didn't get enough graders.

### Export Logic

```python
def export_matching_results(semester: str) -> str:
    """
    Export complete matching results to Excel.
    """
    wb = openpyxl.Workbook()
    
    # Sheet 1: Summary
    ws_summary = wb.active
    ws_summary.title = "Summary"
    
    metrics = get_matching_metrics(semester)
    ws_summary.append(["Matching Results Summary"])
    ws_summary.append([])
    ws_summary.append(["Total Positions", metrics.total_positions])
    ws_summary.append(["Matched Positions", metrics.matched_positions])
    ws_summary.append(["Unmatched Positions", metrics.unmatched_positions])
    ws_summary.append([])
    ws_summary.append(["Student Satisfaction", f"{metrics.student_satisfaction:.1%}"])
    ws_summary.append(["Faculty Satisfaction", f"{metrics.faculty_satisfaction:.1%}"])
    ws_summary.append([])
    ws_summary.append(["Choice Distribution"])
    for choice, count in metrics.choice_distribution.items():
        ws_summary.append([f"{choice} Choice", count])
    
    # Sheet 2: Assignments
    ws_assignments = wb.create_sheet("Assignments")
    ws_assignments.append([
        "Course Number", "Course Title", "VUNetID", "Student Name",
        "Student Email", "Student Preference", "Faculty Rank",
        "Course Grade", "Assignment Type", "Notes"
    ])
    
    assignments = get_final_assignments(semester)
    for assignment in assignments:
        student = get_student(assignment.vunetid)
        course = get_course(assignment.course_number)
        
        ws_assignments.append([
            assignment.course_number,
            course.title,
            assignment.vunetid,
            f"{student.fname} {student.lname}",
            student.email_address,
            get_student_preference(assignment.vunetid, assignment.course_number, semester),
            get_faculty_rank(semester, assignment.course_number, assignment.vunetid),
            get_course_grade(assignment.vunetid, assignment.course_number),
            assignment.assignment_type,
            assignment.notes
        ])
    
    # Sheet 3: Unmatched Students
    ws_unmatched = wb.create_sheet("Unmatched Students")
    ws_unmatched.append(["VUNetID", "Name", "Email", "Choices"])
    
    unmatched = get_unmatched_students(semester)
    for student in unmatched:
        application = get_application(student.vunetid, semester)
        choices = ", ".join(filter(None, [
            application.first_course_choice,
            application.second_course_choice,
            application.third_course_choice,
            application.fourth_course_choice,
            application.fifth_course_choice
        ]))
        ws_unmatched.append([
            student.vunetid,
            f"{student.fname} {student.lname}",
            student.email_address,
            choices
        ])
    
    # Sheet 4: Unfilled Positions
    ws_unfilled = wb.create_sheet("Unfilled Positions")
    ws_unfilled.append(["Course Number", "Title", "Target", "Assigned", "Remaining"])
    
    for course in get_all_courses(semester):
        assigned = count_assignments(semester, course.course_number)
        if assigned < course.target_hiring_number:
            ws_unfilled.append([
                course.course_number,
                course.title,
                course.target_hiring_number,
                assigned,
                course.target_hiring_number - assigned
            ])
    
    # Save
    output_path = f"exports/matching_results_{semester}.xlsx"
    wb.save(output_path)
    
    return output_path
```

---

## Error Handling

All import functions should:
1. Validate file format (Excel, correct columns)
2. Log all errors with row numbers
3. Continue processing after errors (don't fail completely)
4. Return detailed ImportResult with counts and error messages
5. Never commit partial transactions (all-or-nothing per row)

```python
class ImportResult:
    imported: int
    updated: int
    errors: List[str]
    warnings: List[str]
```
