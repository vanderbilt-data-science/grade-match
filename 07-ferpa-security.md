# Grader Assignment System - FERPA Compliance & Security

## FERPA Overview

The Family Educational Rights and Privacy Act (FERPA) protects student education records. This system handles personally identifiable information (PII) and must comply with FERPA requirements.

## Data Classification

### Protected Student Information (PII)
The following fields are protected under FERPA:

**From student_bio table:**
- `emplid` - Employee ID
- `fname`, `lname`, `alias` - Student names
- `email_address` - Contact information
- `graduation` - Educational timeline
- `undergraduate`, `graduate` - Educational status
- `notes` - Any personal notes
- `i9_completed`, `semester_of_i9_completion` - Employment records

**From applications table:**
- `notes` - May contain personal information

**From course_grades table:**
- All grade information (entire table)

**From faculty_rankings table:**
- `notes` - Faculty comments about students

### Sensitive Operational Data
Not FERPA-protected but sensitive:
- Course assignments
- Faculty preferences
- Matching algorithm decisions

### Non-Sensitive Data
Publicly available information:
- Course numbers and titles
- Semester names
- Available positions

---

## FERPA Compliance Requirements

### 1. Access Control

#### Principle of Least Privilege
Only authorized personnel can access student records.

```python
class UserRole(Enum):
    ADMIN = "admin"           # Full access
    COORDINATOR = "coordinator"  # Can view/edit all, no deletions
    FACULTY = "faculty"       # View only for assigned courses
    READ_ONLY = "read_only"   # View aggregated data only

# Permission matrix
PERMISSIONS = {
    UserRole.ADMIN: {
        "students": ["create", "read", "update", "delete"],
        "applications": ["create", "read", "update", "delete"],
        "grades": ["create", "read", "update", "delete"],
        "faculty_rankings": ["create", "read", "update", "delete"],
        "assignments": ["create", "read", "update", "delete"],
        "audit_log": ["read"]
    },
    UserRole.COORDINATOR: {
        "students": ["create", "read", "update"],
        "applications": ["create", "read", "update"],
        "grades": ["create", "read", "update"],
        "faculty_rankings": ["read"],
        "assignments": ["create", "read", "update"],
        "audit_log": ["read"]
    },
    UserRole.FACULTY: {
        "students": ["read"],  # Only for assigned courses
        "faculty_rankings": ["create", "read", "update"],  # Own courses only
        "assignments": ["read"]  # Own courses only
    },
    UserRole.READ_ONLY: {
        "assignments": ["read"],  # Aggregated only, no PII
    }
}
```

#### Authentication Configuration

For local deployment:
```python
# config.py
AUTHORIZED_USERS = {
    "admin@vanderbilt.edu": UserRole.ADMIN,
    "coordinator@vanderbilt.edu": UserRole.COORDINATOR,
    "faculty@vanderbilt.edu": UserRole.FACULTY
}

def is_authorized(email: str) -> bool:
    """Check if user is authorized to access system."""
    return email in AUTHORIZED_USERS

def get_user_role(email: str) -> UserRole:
    """Get user's role for permission checking."""
    return AUTHORIZED_USERS.get(email, UserRole.READ_ONLY)
```

For network deployment (future):
```python
# Use JWT tokens with role claims
# Integrate with Vanderbilt SSO/SAML
```

### 2. Audit Logging

#### Requirements
FERPA requires maintaining records of:
- Who accessed what data
- When data was accessed
- What changes were made
- Why changes were made (when applicable)

#### Implementation

```python
class AuditAction(Enum):
    CREATE = "CREATE"
    READ = "READ"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    EXPORT = "EXPORT"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"

def log_audit_event(
    action: AuditAction,
    table_name: str,
    record_id: Optional[int],
    user_email: str,
    changes: Optional[Dict[str, Any]] = None,
    notes: Optional[str] = None
):
    """
    Log all data access and modifications.
    
    Args:
        action: Type of action performed
        table_name: Database table affected
        record_id: ID of record (if applicable)
        user_email: Email of user performing action
        changes: Before/after values for updates
        notes: Additional context
    """
    from datetime import datetime
    import json
    
    audit_entry = {
        "action": action.value,
        "table_name": table_name,
        "record_id": record_id,
        "user_email": user_email,
        "timestamp": datetime.utcnow(),
        "ip_address": get_client_ip(),
        "changes": json.dumps(changes) if changes else None,
        "notes": notes
    }
    
    # Insert into audit_log table
    db.session.execute(
        insert(audit_log).values(**audit_entry)
    )
    db.session.commit()

# Usage in API endpoints
@router.put("/students/{student_id}")
def update_student(student_id: int, data: StudentUpdate, user: User):
    old_data = get_student(student_id)
    new_data = update_student_record(student_id, data)
    
    # Log the change
    log_audit_event(
        action=AuditAction.UPDATE,
        table_name="student_bio",
        record_id=student_id,
        user_email=user.email,
        changes={
            "before": old_data.dict(),
            "after": new_data.dict()
        }
    )
    
    return new_data
```

#### Audit Log Retention
- **Minimum retention:** 5 years (FERPA requirement)
- **Recommended retention:** 7 years
- **Storage:** Separate audit log database file
- **Backup:** Weekly backups to secure location

### 3. Data Export Restrictions

#### Redaction Policy
When exporting data, remove or redact unnecessary PII:

```python
def export_student_data(
    user: User, 
    include_pii: bool = False
) -> pd.DataFrame:
    """
    Export student data with appropriate restrictions.
    
    Args:
        user: User requesting export
        include_pii: Whether to include PII (requires ADMIN/COORDINATOR role)
    """
    # Check permissions
    if include_pii and user.role not in [UserRole.ADMIN, UserRole.COORDINATOR]:
        raise PermissionError("Insufficient permissions to export PII")
    
    # Get data
    students = get_all_students()
    df = pd.DataFrame([s.dict() for s in students])
    
    if not include_pii:
        # Remove PII columns
        df = df.drop(columns=[
            "emplid", 
            "fname", 
            "lname", 
            "email_address",
            "notes"
        ])
    
    # Log export
    log_audit_event(
        action=AuditAction.EXPORT,
        table_name="student_bio",
        record_id=None,
        user_email=user.email,
        notes=f"Exported {len(df)} records, PII included: {include_pii}"
    )
    
    return df
```

#### Export Types

**Faculty Feedback Forms:**
- Include: VUNetID, name, course performance
- Exclude: Contact info, grades in other courses, personal notes
- Purpose: Course-specific feedback only

**Matching Results:**
- Include: Assignments, course preferences
- Exclude: Detailed personal notes
- Purpose: Administrative record

**Employment Reports:**
- Include: Aggregated statistics
- Exclude: Individual student details
- Purpose: Reporting only

### 4. Data Encryption

#### At Rest
```python
# Encrypt sensitive fields in database
from cryptography.fernet import Fernet

class EncryptionService:
    def __init__(self, key: bytes):
        self.cipher = Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt sensitive data before storing."""
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt(self, data: str) -> str:
        """Decrypt data when retrieving."""
        return self.cipher.decrypt(data.encode()).decode()

# Encrypt these fields:
# - student_bio.emplid
# - student_bio.notes (if contains sensitive info)
# - faculty_rankings.notes
```

#### In Transit
For local deployment:
- HTTPS not required (localhost only)

For network deployment:
- **Mandatory:** HTTPS/TLS for all connections
- **Recommended:** Certificate pinning
- **Required:** Secure WebSocket (WSS)

### 5. Data Retention & Deletion

#### Retention Policy
```python
class RetentionPolicy:
    """
    FERPA allows institutions to maintain records, but good practice
    is to only keep what's needed.
    """
    
    # Keep active semester data indefinitely
    CURRENT_SEMESTER_RETENTION = None
    
    # Archive old semester data after 3 years
    ARCHIVED_SEMESTER_RETENTION = 3 * 365  # days
    
    # Keep audit logs for 7 years
    AUDIT_LOG_RETENTION = 7 * 365  # days
    
    # Delete applications from students who don't enroll
    UNENROLLED_APPLICATION_RETENTION = 1 * 365  # days

def archive_old_semesters():
    """
    Archive data from old semesters to separate database.
    Run this annually.
    """
    cutoff_date = datetime.now() - timedelta(days=RetentionPolicy.ARCHIVED_SEMESTER_RETENTION)
    
    # Find old semesters
    old_semesters = get_semesters_before(cutoff_date)
    
    for semester in old_semesters:
        # Export to archive database
        export_semester_data(semester, "archive.db")
        
        # Optionally delete from main database
        # (Only do this if storage is a concern)
        # delete_semester_data(semester)
        
        log_audit_event(
            action=AuditAction.EXPORT,
            table_name="semesters",
            record_id=semester.id,
            user_email="system",
            notes=f"Archived semester {semester.notation}"
        )
```

#### Right to Deletion
Students have the right to request deletion of their records:

```python
def delete_student_records(vunetid: str, user: User):
    """
    Delete all records for a student.
    CAUTION: This is irreversible!
    
    Should only be used when:
    1. Student requests deletion
    2. Legal requirement to delete
    3. Approved by admin
    """
    if user.role != UserRole.ADMIN:
        raise PermissionError("Only admins can delete student records")
    
    # Log before deleting
    log_audit_event(
        action=AuditAction.DELETE,
        table_name="student_bio",
        record_id=None,
        user_email=user.email,
        notes=f"Deleting all records for {vunetid}"
    )
    
    # Delete in order (respect foreign keys)
    delete_faculty_rankings(vunetid=vunetid)
    delete_applications(vunetid=vunetid)
    delete_course_grades(vunetid=vunetid)
    delete_employment_records(vunetid=vunetid)
    delete_final_assignments(vunetid=vunetid)
    delete_student_bio(vunetid=vunetid)
    
    # Note: Audit log entries are NEVER deleted (FERPA requirement)
```

---

## Security Best Practices

### 1. Secure File Storage

```python
import os
from pathlib import Path

# Secure file permissions
DATA_DIR = Path.home() / "grader_system"
UPLOAD_DIR = DATA_DIR / "uploads"
EXPORT_DIR = DATA_DIR / "exports"
BACKUP_DIR = DATA_DIR / "backups"

def setup_secure_directories():
    """Create data directories with secure permissions."""
    for directory in [DATA_DIR, UPLOAD_DIR, EXPORT_DIR, BACKUP_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
        
        # Set restrictive permissions (owner only)
        # Unix: 700 (rwx------)
        # Windows: Restrict to current user
        os.chmod(directory, 0o700)

def save_uploaded_file(file, filename: str) -> Path:
    """Save uploaded file securely."""
    # Validate filename to prevent path traversal
    safe_filename = Path(filename).name
    
    file_path = UPLOAD_DIR / safe_filename
    
    # Save file
    with open(file_path, "wb") as f:
        f.write(file.read())
    
    # Set restrictive permissions
    os.chmod(file_path, 0o600)  # rw-------
    
    return file_path
```

### 2. Input Validation

```python
from pydantic import BaseModel, EmailStr, validator
import re

class StudentCreate(BaseModel):
    vunetid: str
    fname: str
    lname: str
    email_address: EmailStr
    
    @validator("vunetid")
    def validate_vunetid(cls, v):
        """Validate VUNetID format."""
        if not re.match(r"^[a-z0-9]{3,20}$", v):
            raise ValueError("Invalid VUNetID format")
        return v.lower()
    
    @validator("fname", "lname")
    def validate_name(cls, v):
        """Validate name doesn't contain special characters."""
        if not re.match(r"^[A-Za-z\s\-\']+$", v):
            raise ValueError("Name contains invalid characters")
        return v.strip()

# Use Pydantic models for ALL API inputs
# This prevents SQL injection and other attacks
```

### 3. SQL Injection Prevention

SQLAlchemy ORM handles this automatically, but be careful with raw SQL:

```python
# ❌ DANGEROUS - Never do this
def get_student_by_name(name: str):
    query = f"SELECT * FROM student_bio WHERE fname = '{name}'"
    return db.execute(query)

# ✅ SAFE - Use parameterized queries
def get_student_by_name(name: str):
    from sqlalchemy import text
    query = text("SELECT * FROM student_bio WHERE fname = :name")
    return db.execute(query, {"name": name})

# ✅ BEST - Use ORM
def get_student_by_name(name: str):
    return db.query(StudentBio).filter(StudentBio.fname == name).all()
```

### 4. Error Handling

Don't leak sensitive information in error messages:

```python
# ❌ BAD - Leaks database structure
@router.get("/students/{vunetid}")
def get_student(vunetid: str):
    try:
        student = db.query(StudentBio).filter_by(vunetid=vunetid).one()
        return student
    except Exception as e:
        return {"error": str(e)}  # Might expose SQL query details!

# ✅ GOOD - Generic error messages
@router.get("/students/{vunetid}")
def get_student(vunetid: str):
    try:
        student = db.query(StudentBio).filter_by(vunetid=vunetid).one()
        return student
    except NoResultFound:
        raise HTTPException(status_code=404, detail="Student not found")
    except Exception as e:
        # Log full error for debugging
        logger.error(f"Error fetching student {vunetid}: {e}")
        # Return generic error to user
        raise HTTPException(status_code=500, detail="Internal server error")
```

### 5. Backup Security

```python
import shutil
from datetime import datetime

def create_backup(user: User):
    """Create encrypted backup of database."""
    if user.role != UserRole.ADMIN:
        raise PermissionError("Only admins can create backups")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"grader_system_backup_{timestamp}.db"
    backup_path = BACKUP_DIR / backup_name
    
    # Copy database file
    shutil.copy2(DATA_DIR / "grader_hiring.db", backup_path)
    
    # Set restrictive permissions
    os.chmod(backup_path, 0o600)
    
    # Optional: Encrypt backup file
    encrypt_file(backup_path)
    
    # Log backup creation
    log_audit_event(
        action=AuditAction.EXPORT,
        table_name="database",
        record_id=None,
        user_email=user.email,
        notes=f"Created backup: {backup_name}"
    )
    
    return backup_path
```

---

## Compliance Checklist

### Initial Setup
- [ ] Configure authorized users list
- [ ] Set up audit logging
- [ ] Enable database encryption for sensitive fields
- [ ] Configure secure file permissions
- [ ] Set up automatic backups

### Ongoing Operations
- [ ] Review audit logs monthly
- [ ] Verify backup integrity monthly
- [ ] Update authorized users list as needed
- [ ] Archive old semester data annually
- [ ] Review and update security policies annually

### Before Each Semester
- [ ] Review access permissions
- [ ] Clean up old temporary files
- [ ] Verify audit log is functioning
- [ ] Test backup/restore process
- [ ] Review data retention policy compliance

### Annual Compliance Review
- [ ] Audit all user access
- [ ] Review all data exports from past year
- [ ] Verify audit log retention (7 years)
- [ ] Update security documentation
- [ ] Train new staff on FERPA requirements

---

## Incident Response

### Data Breach Protocol

If student data is potentially compromised:

1. **Immediate Actions**
   - Disconnect system from network
   - Preserve audit logs
   - Identify scope of breach

2. **Investigation**
   - Review audit logs for unauthorized access
   - Identify affected records
   - Determine how breach occurred

3. **Notification**
   - Notify Vanderbilt IT Security immediately
   - Notify affected students within 48 hours (FERPA requirement)
   - Document all notifications

4. **Remediation**
   - Fix vulnerability
   - Reset all passwords
   - Review and update security policies
   - Provide additional training if needed

5. **Documentation**
   - Create incident report
   - Document lessons learned
   - Update security procedures
   - Keep records for 7 years

### Contact Information

**Vanderbilt IT Security**
- Email: security@vanderbilt.edu
- Phone: (615) 343-4357

**FERPA Compliance Officer**
- Contact: [To be filled in]

---

## Training Requirements

All users must be trained on:
- [ ] What is FERPA and why it matters
- [ ] What information is protected
- [ ] How to handle student records properly
- [ ] When and how to report potential violations
- [ ] Consequences of FERPA violations

**Training frequency:** Annual refresher required
