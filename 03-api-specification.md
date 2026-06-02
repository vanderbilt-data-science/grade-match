# Grader Assignment System - API Specification

## Base URL
`http://localhost:8000/api/v1`

## Authentication
Currently local-only deployment. Future: JWT tokens or session-based auth.

## Common Response Formats

### Success Response
```json
{
  "status": "success",
  "data": { ... },
  "message": "Optional success message"
}
```

### Error Response
```json
{
  "status": "error",
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": { ... }
  }
}
```

### Paginated Response
```json
{
  "status": "success",
  "data": [ ... ],
  "pagination": {
    "page": 1,
    "page_size": 50,
    "total_items": 150,
    "total_pages": 3
  }
}
```

---

## Semesters

### List Semesters
```
GET /semesters
```

**Response:**
```json
{
  "status": "success",
  "data": [
    {
      "id": 1,
      "notation": "F25",
      "name": "Fall 2025",
      "sort_order": 202503,
      "is_active": true,
      "created_at": "2025-01-15T10:00:00Z",
      "updated_at": "2025-01-15T10:00:00Z"
    }
  ]
}
```

### Create Semester
```
POST /semesters
```

**Request Body:**
```json
{
  "notation": "F25",
  "name": "Fall 2025",
  "sort_order": 202503,
  "is_active": true
}
```

### Update Semester
```
PUT /semesters/{id}
```

### Delete Semester
```
DELETE /semesters/{id}
```

---

## Students

### List Students
```
GET /students?page=1&page_size=50&current_applicant=true
```

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `page_size` (int): Items per page (default: 50, max: 100)
- `current_applicant` (bool): Filter by current applicant status
- `search` (string): Search by name or VUNetID

**Response:**
```json
{
  "status": "success",
  "data": [
    {
      "id": 1,
      "vunetid": "smithj1",
      "fname": "John",
      "lname": "Smith",
      "alias": null,
      "email_address": "john.smith@vanderbilt.edu",
      "graduation": "S27",
      "undergraduate": -1,
      "graduate": 0,
      "current_applicant": true,
      "do_not_hire": false,
      "previous_grader": false,
      "i9_completed": false,
      "semester_of_i9_completion": null
    }
  ],
  "pagination": { ... }
}
```

### Get Student by ID
```
GET /students/{id}
```

### Get Student by VUNetID
```
GET /students/vunetid/{vunetid}
```

### Create Student
```
POST /students
```

**Request Body:**
```json
{
  "vunetid": "smithj1",
  "fname": "John",
  "lname": "Smith",
  "email_address": "john.smith@vanderbilt.edu",
  "graduation": "S27",
  "undergraduate": -1,
  "graduate": 0
}
```

### Update Student
```
PUT /students/{id}
```

### Bulk Import Students
```
POST /students/import
Content-Type: multipart/form-data
```

**Form Data:**
- `file`: Excel file

**Response:**
```json
{
  "status": "success",
  "data": {
    "imported": 45,
    "updated": 5,
    "errors": [
      {
        "row": 12,
        "error": "Missing required field: email_address"
      }
    ]
  }
}
```

---

## Courses

### List Courses
```
GET /courses?currently_offered=true
```

### Get Course
```
GET /courses/{id}
```

### Create Course
```
POST /courses
```

**Request Body:**
```json
{
  "course_number": "2212",
  "title": "Discrete Mathematics",
  "currently_offered": true,
  "target_hiring_number": 5
}
```

### Update Course
```
PUT /courses/{id}
```

---

## Applications

### List Applications
```
GET /applications?semester=F25&page=1
```

**Query Parameters:**
- `semester` (string): Filter by semester notation
- `vunetid` (string): Filter by student
- `page`, `page_size`: Pagination

### Get Application
```
GET /applications/{id}
```

### Create Application
```
POST /applications
```

**Request Body:**
```json
{
  "vunetid": "smithj1",
  "semester": "F25",
  "first_course_choice": "2212",
  "second_course_choice": "3250",
  "third_course_choice": "3251",
  "fourth_course_choice": null,
  "fifth_course_choice": null,
  "notes": "Prefers morning sections"
}
```

### Update Application
```
PUT /applications/{id}
```

### Bulk Import Applications
```
POST /applications/import
Content-Type: multipart/form-data
```

**Form Data:**
- `file`: Excel file
- `semester`: Semester notation

---

## Course Grades

### List Grades
```
GET /grades?vunetid=smithj1
```

### Bulk Import Grades (OAS)
```
POST /grades/import
Content-Type: multipart/form-data
```

**Form Data:**
- `file`: Excel file from OAS
- `semester`: Semester notation

---

## Faculty Rankings

### List Rankings
```
GET /faculty-rankings?semester=F25&course_number=2212
```

### Create/Update Ranking
```
POST /faculty-rankings
```

**Request Body:**
```json
{
  "semester": "F25",
  "course_number": "2212",
  "vunetid": "smithj1",
  "faculty_rank": 1,
  "student_preference": 1,
  "notes": "Strong performer in class"
}
```

### Export Faculty Feedback Form
```
GET /faculty-rankings/export-form?semester=F25&course_number=2212
```

**Response:** Excel file download

### Import Faculty Feedback
```
POST /faculty-rankings/import
Content-Type: multipart/form-data
```

---

## Matching

### Prepare Worksheet
Populates course_assignment_worksheet with all valid student-course combinations.

```
POST /matching/prepare-worksheet
```

**Request Body:**
```json
{
  "semester": "F25"
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "combinations_created": 245,
    "students": 49,
    "courses": 15
  }
}
```

### Run Matching Algorithm
```
POST /matching/run
```

**Request Body:**
```json
{
  "semester": "F25",
  "algorithm": "gale-shapley",
  "options": {
    "respect_do_not_hire": true,
    "allow_rank_3_assignments": false
  }
}
```

> **Note:** There is no `prefer_previous_graders` option. Returning graders are placed
> via the REDCap pre-process *before* the matcher runs (see `04-matching-algorithm.md`);
> previous-grader status never reaches this algorithm.

**Response:**
```json
{
  "status": "success",
  "data": {
    "total_positions": 50,
    "matched_positions": 42,
    "unmatched_positions": 8,
    "student_satisfaction": 0.85,
    "faculty_satisfaction": 0.92,
    "is_stable": true,
    "assignments": [
      {
        "vunetid": "smithj1",
        "course_number": "2212",
        "student_preference": 1,
        "faculty_rank": 1,
        "match_justification": "First choice, faculty rank 1"
      }
    ]
  }
}
```

### Get Matching Results
```
GET /matching/results?semester=F25
```

### Update Manual Assignment
```
POST /matching/manual-assignment
```

**Request Body:**
```json
{
  "semester": "F25",
  "vunetid": "smithj1",
  "course_number": "3251",
  "reason": "Special arrangement with faculty"
}
```

### Finalize Assignments
Moves matched assignments to final_assignments table.

```
POST /matching/finalize
```

**Request Body:**
```json
{
  "semester": "F25"
}
```

---

## Reports

### Get Dashboard Stats
```
GET /reports/dashboard?semester=F25
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "total_applications": 49,
    "total_positions": 50,
    "matched_positions": 42,
    "pending_faculty_feedback": 12,
    "applications_by_choice": {
      "first_choice": 20,
      "second_choice": 15,
      "third_choice": 10,
      "fourth_choice": 3,
      "fifth_choice": 1
    },
    "faculty_feedback_completion": {
      "complete": 10,
      "partial": 3,
      "not_started": 2
    }
  }
}
```

### Export Matching Results
```
GET /reports/export-matching?semester=F25&format=xlsx
```

**Response:** Excel file download

### Export Employment Records
```
GET /reports/employment-history?start_semester=F24&end_semester=F25
```

---

## WebSocket Events

### Connect
```
ws://localhost:8000/ws
```

### Events Sent to Client

#### table_updated
```json
{
  "event": "table_updated",
  "table": "applications",
  "action": "create",
  "record_id": 123,
  "timestamp": "2025-01-15T10:30:00Z"
}
```

#### user_joined
```json
{
  "event": "user_joined",
  "user_email": "admin@vanderbilt.edu",
  "timestamp": "2025-01-15T10:30:00Z"
}
```

#### record_locked
```json
{
  "event": "record_locked",
  "table": "applications",
  "record_id": 123,
  "locked_by": "admin@vanderbilt.edu",
  "timestamp": "2025-01-15T10:30:00Z"
}
```

### Events Sent from Client

#### subscribe_table
```json
{
  "action": "subscribe",
  "table": "applications"
}
```

#### lock_record
```json
{
  "action": "lock_record",
  "table": "applications",
  "record_id": 123
}
```

---

## Error Codes

| Code | Description |
|------|-------------|
| `VALIDATION_ERROR` | Request validation failed |
| `NOT_FOUND` | Resource not found |
| `DUPLICATE_ENTRY` | Unique constraint violation |
| `FOREIGN_KEY_ERROR` | Foreign key constraint violation |
| `IMPORT_ERROR` | Excel import failed |
| `MATCHING_ERROR` | Matching algorithm error |
| `CONCURRENT_MODIFICATION` | Record was modified by another user |
| `PERMISSION_DENIED` | User lacks permission for action |
| `DATABASE_ERROR` | Database operation failed |

---

## Rate Limiting

No rate limiting for local deployment. If deployed to network:
- 100 requests per minute per user
- 429 Too Many Requests response when exceeded

---

## CORS Configuration

For local development:
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```
