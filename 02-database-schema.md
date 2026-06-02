# Grader Assignment System - Database Schema

## Overview
SQLite database with WAL (Write-Ahead Logging) mode enabled for concurrent access.

**Database file location:** `~/grader_system/grader_hiring.db`

## Core Tables

### 1. Semesters
Tracks academic semesters for organizing data by term.

```sql
CREATE TABLE semesters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    notation TEXT NOT NULL UNIQUE,  -- e.g., "F25", "S26"
    name TEXT NOT NULL,              -- e.g., "Fall 2025"
    sort_order INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Example data:**
- notation: "F25", name: "Fall 2025", sort_order: 202503
- notation: "S26", name: "Spring 2026", sort_order: 202601

### 2. Student Bio
Core student information, persistent across semesters.

```sql
CREATE TABLE student_bio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vunetid TEXT NOT NULL UNIQUE,
    emplid TEXT,
    fname TEXT NOT NULL,
    lname TEXT NOT NULL,
    alias TEXT,                      -- Preferred name
    email_address TEXT NOT NULL,
    graduation TEXT,                 -- e.g., "S27"
    undergraduate INTEGER,           -- -1 = yes, 0 = no
    graduate INTEGER,                -- -1 = yes, 0 = no
    overall_gpa REAL,                -- cumulative GPA, sourced from the OAS export (see 05-excel-specification.md)
    current_applicant BOOLEAN DEFAULT TRUE,
    do_not_hire BOOLEAN DEFAULT FALSE,
    previous_grader BOOLEAN DEFAULT FALSE,  -- DISPLAY ONLY (shown on faculty feedback form); NOT a matcher tiebreaker
    notes TEXT,
    i9_completed BOOLEAN DEFAULT FALSE,
    semester_of_i9_completion TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (graduation) REFERENCES semesters(notation),
    FOREIGN KEY (semester_of_i9_completion) REFERENCES semesters(notation)
);
```

**FERPA Note:** This table contains PII. Access must be logged and restricted.

### 3. Course Details
Information about courses available for grading positions.

```sql
CREATE TABLE course_details (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_number TEXT NOT NULL UNIQUE,  -- e.g., "2212", "389101F25"
    title TEXT,
    currently_offered BOOLEAN DEFAULT TRUE,
    target_hiring_number INTEGER DEFAULT 0,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 4. Applications
Student applications for grading positions (per semester).

```sql
CREATE TABLE applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vunetid TEXT NOT NULL,
    semester TEXT NOT NULL,
    first_course_choice TEXT,
    second_course_choice TEXT,
    third_course_choice TEXT,
    fourth_course_choice TEXT,
    fifth_course_choice TEXT,
    notes TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    application_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    FOREIGN KEY (first_course_choice) REFERENCES course_details(course_number),
    FOREIGN KEY (second_course_choice) REFERENCES course_details(course_number),
    FOREIGN KEY (third_course_choice) REFERENCES course_details(course_number),
    FOREIGN KEY (fourth_course_choice) REFERENCES course_details(course_number),
    FOREIGN KEY (fifth_course_choice) REFERENCES course_details(course_number),
    UNIQUE(vunetid, semester)
);
```

### 5. Course Grades
Student grades from OAS (Office of Academic Services) export.

```sql
CREATE TABLE course_grades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vunetid TEXT NOT NULL,
    course_number TEXT NOT NULL,
    section TEXT,
    semester TEXT NOT NULL,
    grade TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    FOREIGN KEY (course_number) REFERENCES course_details(course_number),
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    UNIQUE(vunetid, course_number, section, semester)
);
```

### 6. Faculty Rankings
Faculty feedback on student suitability for grading positions.

```sql
CREATE TABLE faculty_rankings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    semester TEXT NOT NULL,
    course_number TEXT NOT NULL,
    vunetid TEXT NOT NULL,
    faculty_rank INTEGER NOT NULL,   -- 1=Best, 2=Acceptable, 3=Not suitable
    student_preference INTEGER,      -- Which choice was this course for student (1-5)
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    FOREIGN KEY (course_number) REFERENCES course_details(course_number),
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    UNIQUE(semester, course_number, vunetid),
    CHECK (faculty_rank IN (1, 2, 3)),
    CHECK (student_preference IN (1, 2, 3, 4, 5))
);
```

**Faculty Rank Legend:**
- 1 = Best choice (ideal grader)
- 2 = Acceptable (would work fine)
- 3 = Not suitable (please do not assign)

### 7. Course Assignment Worksheet
Working table for the matching algorithm and manual adjustments.

```sql
CREATE TABLE course_assignment_worksheet (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    semester TEXT NOT NULL,
    vunetid TEXT NOT NULL,
    course_number TEXT NOT NULL,
    student_preference INTEGER,
    faculty_rank INTEGER,
    course_grade TEXT,
    overall_gpa REAL,
    is_matched BOOLEAN DEFAULT FALSE,
    match_justification TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    FOREIGN KEY (course_number) REFERENCES course_details(course_number)
);
```

### 8. Final Assignments
Confirmed grader-to-course assignments.

```sql
CREATE TABLE final_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    semester TEXT NOT NULL,
    vunetid TEXT NOT NULL,
    course_number TEXT NOT NULL,
    assignment_type TEXT,  -- "automatic", "manual", "override"
    assigned_by TEXT,
    assigned_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    confirmed BOOLEAN DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    FOREIGN KEY (course_number) REFERENCES course_details(course_number),
    UNIQUE(semester, vunetid, course_number)
);
```

### 9. Employment Records
Historical employment tracking for reporting.

```sql
CREATE TABLE employment_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vunetid TEXT NOT NULL,
    semester TEXT NOT NULL,
    course_number TEXT NOT NULL,
    employment_status TEXT,  -- "hired", "declined", "terminated"
    start_date DATE,
    end_date DATE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vunetid) REFERENCES student_bio(vunetid),
    FOREIGN KEY (semester) REFERENCES semesters(notation),
    FOREIGN KEY (course_number) REFERENCES course_details(course_number)
);
```

### 10. Audit Log
FERPA-compliant audit trail for all data access and modifications.

```sql
CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,        -- "CREATE", "READ", "UPDATE", "DELETE", "EXPORT"
    table_name TEXT NOT NULL,
    record_id INTEGER,
    user_email TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT,
    changes TEXT,                -- JSON of before/after values
    notes TEXT
);
```

## Indexes for Performance

```sql
-- Student bio lookups
CREATE INDEX idx_student_bio_vunetid ON student_bio(vunetid);
CREATE INDEX idx_student_bio_current ON student_bio(current_applicant);

-- Applications by semester
CREATE INDEX idx_applications_semester ON applications(semester);
CREATE INDEX idx_applications_vunetid ON applications(vunetid);

-- Course grades lookups
CREATE INDEX idx_course_grades_vunetid ON course_grades(vunetid);
CREATE INDEX idx_course_grades_course ON course_grades(course_number);

-- Faculty rankings
CREATE INDEX idx_faculty_rankings_semester ON faculty_rankings(semester);
CREATE INDEX idx_faculty_rankings_course ON faculty_rankings(course_number);

-- Assignments
CREATE INDEX idx_final_assignments_semester ON final_assignments(semester);
CREATE INDEX idx_final_assignments_vunetid ON final_assignments(vunetid);

-- Audit log queries
CREATE INDEX idx_audit_log_timestamp ON audit_log(timestamp);
CREATE INDEX idx_audit_log_table ON audit_log(table_name);
CREATE INDEX idx_audit_log_user ON audit_log(user_email);
```

## Entity Relationships

```
semesters
    ├── applications (1:N)
    ├── course_grades (1:N)
    ├── faculty_rankings (1:N)
    ├── course_assignment_worksheet (1:N)
    ├── final_assignments (1:N)
    └── employment_records (1:N)

student_bio
    ├── applications (1:N)
    ├── course_grades (1:N)
    ├── faculty_rankings (1:N)
    ├── course_assignment_worksheet (1:N)
    ├── final_assignments (1:N)
    └── employment_records (1:N)

course_details
    ├── applications (1:N) - via choice fields
    ├── course_grades (1:N)
    ├── faculty_rankings (1:N)
    ├── course_assignment_worksheet (1:N)
    ├── final_assignments (1:N)
    └── employment_records (1:N)
```

## SQLite Configuration

Enable WAL mode for concurrent access:

```python
import sqlite3

conn = sqlite3.connect('grader_hiring.db')
conn.execute('PRAGMA journal_mode=WAL')
conn.execute('PRAGMA synchronous=NORMAL')
conn.execute('PRAGMA cache_size=10000')
conn.execute('PRAGMA temp_store=MEMORY')
conn.execute('PRAGMA foreign_keys=ON')
conn.commit()
```

## Data Migration Notes

When migrating from Access:
1. Export each Access table to CSV
2. Clean/normalize data as needed
3. Import in dependency order (semesters → student_bio → course_details → everything else)
4. Verify foreign key relationships
5. Run validation queries to ensure data integrity
