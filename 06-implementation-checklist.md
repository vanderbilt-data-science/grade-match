# Grader Assignment System - Implementation Checklist

## Timeline Overview

**Driving constraint (Oct 6 working session):** The Fall hiring cycle needs a usable system in **~3 weeks**, not 15. Julie's reaction to the original 15-week plan: "we're not doing it."

**MVP (3 weeks — must hit Fall cycle):**
- **Week 1:** Backend models + ingestion (Kuali, OAS, REDCap returning graders), schema-validation gate, secure/unsecure two-zone scaffolding (see `07-ferpa-security.md`)
- **Week 2:** Faculty-proposing Gale-Shapley matcher passes the Fall 2024 **coverage** test (every F24-placed student gets placed somewhere qualifying)
- **Week 3:** Offer/accept/decline loop via REDCap, manual-override UI (minimal), parallel run against Julie's legacy Access DB

**Post-MVP hardening (timeline flexible):**
- Real-time multi-user features (Phase 5 below)
- Full E2E test suite (Phase 6)
- Documentation, deployment artifacts, training materials (Phase 7)
- Production handoff (Phase 8)

The phased plan below is preserved as the **post-MVP hardening tail**. Do not block MVP delivery on its completeness.

---

## Phase 1: Core Backend (Weeks 1-2)

### Project Setup
- [ ] Initialize Git repository with .gitignore
- [ ] Set up Python virtual environment
- [ ] Create project directory structure
  ```
  grader-system/
  ├── backend/
  │   ├── app/
  │   │   ├── models/
  │   │   ├── schemas/
  │   │   ├── api/
  │   │   ├── services/
  │   │   ├── utils/
  │   │   └── main.py
  │   ├── tests/
  │   ├── alembic/
  │   └── requirements.txt
  ├── frontend/
  └── docs/
  ```
- [ ] Install dependencies (FastAPI, SQLAlchemy, pytest, etc.)
- [ ] Configure development tools (black, ruff, mypy)
- [ ] Set up pre-commit hooks

### Database Layer
- [ ] Create SQLAlchemy models for all tables
  - [ ] Semesters model
  - [ ] StudentBio model
  - [ ] CourseDetails model
  - [ ] Applications model
  - [ ] CourseGrades model
  - [ ] FacultyRankings model
  - [ ] CourseAssignmentWorksheet model
  - [ ] FinalAssignments model
  - [ ] EmploymentRecords model
  - [ ] AuditLog model
- [ ] Configure SQLite with WAL mode
- [ ] Set up Alembic for migrations
- [ ] Create initial migration script
- [ ] Add database indexes for performance
- [ ] Test concurrent access scenarios

### API Foundation
- [ ] Create Pydantic schemas for all models
  - [ ] Request schemas
  - [ ] Response schemas
  - [ ] Validation rules
- [ ] Build basic CRUD endpoints for Semesters
- [ ] Build basic CRUD endpoints for Students
- [ ] Build basic CRUD endpoints for Courses
- [ ] Implement pagination helpers
- [ ] Add error handling middleware
- [ ] Configure CORS for local development

### Testing
- [ ] Write unit tests for all models
- [ ] Write unit tests for Pydantic schemas
- [ ] Set up pytest fixtures for test data
- [ ] Achieve 90%+ code coverage on core models
- [ ] Test database connection pooling
- [ ] Test WAL mode concurrent access

### Logging & Audit
- [ ] Implement audit logging service
- [ ] Log all CRUD operations
- [ ] Add structured logging with timestamps
- [ ] Create log rotation configuration

**Deliverable:** Working backend with database, basic API endpoints, and tests.

---

## Phase 2: Excel Processing (Weeks 3-4)

### Student Bio Import
- [ ] Create Excel parser for Kuali student export
- [ ] Implement column mapping logic
- [ ] Add data validation (email format, required fields)
- [ ] Handle duplicate VUNetIDs (update vs insert)
- [ ] Test with sample data
- [ ] Write unit tests for import logic
- [ ] Create API endpoint for upload

### Applications Import
- [ ] Create Excel parser for applications
- [ ] Validate course choice references
- [ ] Handle missing/invalid course numbers
- [ ] Test with sample data
- [ ] Write unit tests
- [ ] Create API endpoint for upload

### OAS Grades Import
- [ ] Create Excel parser for OAS grades export
- [ ] Handle grade normalization (A+, A, A-, etc.)
- [ ] Handle duplicate entries (update latest)
- [ ] Test with sample data
- [ ] Write unit tests
- [ ] Create API endpoint for upload

### Faculty Rankings Import
- [ ] Create Excel parser for faculty feedback
- [ ] Validate faculty rank values (1, 2, 3)
- [ ] Handle incomplete forms
- [ ] Test with sample data
- [ ] Write unit tests
- [ ] Create API endpoint for upload

### Faculty Feedback Export
- [ ] Create Excel template generator
- [ ] Add styling (colors, fonts, column widths)
- [ ] Include student information and context
- [ ] Add data validation for input cells
- [ ] Test template generation
- [ ] Create API endpoint for download

### Matching Results Export
- [ ] Create multi-sheet Excel workbook
- [ ] Generate summary statistics
- [ ] Export assignments table
- [ ] Export unmatched students
- [ ] Export unfilled positions
- [ ] Add formatting and charts
- [ ] Test with sample data
- [ ] Create API endpoint for download

### Integration Testing
- [ ] Test full import workflow with historical data
- [ ] Test error handling for malformed Excel files
- [ ] Test with large datasets (150+ rows)
- [ ] Verify data integrity after import
- [ ] Test export → re-import cycle

**Deliverable:** Complete Excel import/export functionality with comprehensive tests.

---

## Phase 3: Matching Algorithm (Weeks 5-6)

### Gale-Shapley Implementation
- [ ] Implement core **faculty-proposing** Gale-Shapley algorithm
- [ ] Build student preference list generator
- [ ] Build faculty preference list generator
- [ ] Implement tiebreaking logic
  - [ ] Course grade scoring
  - [ ] GPA consideration
  - [ ] Student preference weight
  - [ ] (NO previous-grader bonus — returning graders are placed via REDCap pre-process)
- [ ] Add iteration loop until stable
- [ ] Implement stability verification
- [ ] Implement re-match-on-decline loop (post-offer)

### Constraint Handling
- [ ] Apply "do_not_hire" flag constraint
- [ ] Apply faculty rank 3 (not suitable) constraint
- [ ] Check course grade requirements
- [ ] Enforce course capacity limits
- [ ] Handle students with no valid choices
- [ ] Handle courses with no qualified applicants

### Worksheet Preparation
- [ ] Build course assignment worksheet populator
- [ ] Calculate all valid student-course pairs
- [ ] Pre-compute grades and GPAs
- [ ] Store in worksheet table
- [ ] Create API endpoint for worksheet preparation

### Matching Execution
- [ ] Create matching service
- [ ] Run algorithm on worksheet data
- [ ] Generate match justifications
- [ ] Calculate matching metrics
  - [ ] Student satisfaction score
  - [ ] Faculty satisfaction score
  - [ ] Choice distribution
  - [ ] Stability check
- [ ] Create API endpoint for matching execution

### Manual Overrides
- [ ] Implement manual assignment function
- [ ] Validate manual assignments
- [ ] Check capacity constraints
- [ ] Update matching metrics after override
- [ ] Log all manual changes
- [ ] Create API endpoints for manual adjustments

### Testing
- [ ] Write unit tests for preference list building
- [ ] Write unit tests for tiebreaking logic
- [ ] Write unit tests for constraint application
- [ ] Write unit tests for stability verification
- [ ] Test with synthetic data (2x2, 3x3, 5x5 scenarios)
- [ ] **Test with Fall 2024 historical data (PASS: every F24-placed student gets placed somewhere qualifying — coverage, not identity)**
- [ ] Test edge cases (no preferences, all rank 3, etc.)
- [ ] Test re-match-on-decline loop
- [ ] Achieve 95%+ code coverage on matching logic

**Deliverable:** Working matching algorithm that passes Fall 2024 validation test.

---

## Phase 4: Frontend UI (Weeks 7-10)

### Project Setup
- [ ] Initialize React + TypeScript + Vite project
- [ ] Install shadcn/ui components
- [ ] Set up TanStack Query for data fetching
- [ ] Configure Tailwind CSS
- [ ] Set up React Router for navigation
- [ ] Create base layout with navigation

### Core Components
- [ ] Build data table component (reusable)
- [ ] Build form components (inputs, selects, etc.)
- [ ] Build modal/dialog component
- [ ] Build toast notification system
- [ ] Build loading states
- [ ] Build error boundaries

### Dashboard Page
- [ ] Create dashboard layout
- [ ] Add semester selector
- [ ] Display key metrics (applications, matches, etc.)
- [ ] Show quick stats cards
- [ ] Add recent activity feed
- [ ] Create charts for choice distribution

### Students Management
- [ ] Create students list page with table
- [ ] Add search and filtering
- [ ] Build student detail modal
- [ ] Implement create student form
- [ ] Implement edit student form
- [ ] Add bulk import UI
- [ ] Show import results and errors
- [ ] Add export to Excel button

### Courses Management
- [ ] Create courses list page
- [ ] Add filtering by currently_offered
- [ ] Build course detail modal
- [ ] Implement create course form
- [ ] Implement edit course form
- [ ] Show target hiring numbers

### Applications Management
- [ ] Create applications list page
- [ ] Filter by semester
- [ ] Show student details inline
- [ ] Show course choices
- [ ] Implement create application form
- [ ] Implement edit application form
- [ ] Add bulk import UI
- [ ] Show validation errors

### Import Wizard
- [ ] Create multi-step import wizard
- [ ] Step 1: Choose import type
- [ ] Step 2: Upload Excel file
- [ ] Step 3: Preview data
- [ ] Step 4: Confirm and import
- [ ] Step 5: Show results (success/errors)
- [ ] Add progress indicators
- [ ] Handle and display errors clearly

### Matching Interface
- [ ] Create matching workflow page
- [ ] Step 1: Prepare worksheet (show progress)
- [ ] Step 2: Review worksheet data
- [ ] Step 3: Run matching (show algorithm progress)
- [ ] Step 4: Review results
- [ ] Show matching metrics prominently
- [ ] Display assignments table
- [ ] Show unmatched students
- [ ] Show unfilled positions

### Manual Assignment Adjustments
- [ ] Build drag-and-drop interface for reassignments
- [ ] Show conflict warnings
- [ ] Require justification for changes
- [ ] Update metrics in real-time
- [ ] Add undo capability
- [ ] Highlight manual vs automatic assignments

### Employment Records
- [ ] Create employment tracking page
- [ ] Show historical assignments
- [ ] Track hire status (hired, declined, terminated)
- [ ] Add start/end dates
- [ ] Generate reports by semester

### Reports & Export
- [ ] Create reports page
- [ ] Export matching results to Excel
- [ ] Export faculty feedback forms
- [ ] Generate employment history reports
- [ ] Create printable assignment lists

### Component Testing
- [ ] Write tests for all major components
- [ ] Test form validations
- [ ] Test table interactions
- [ ] Test modal behaviors
- [ ] Test error states
- [ ] Achieve 80%+ component test coverage

**Deliverable:** Complete, user-friendly web interface for all system functions.

---

## Phase 5: Real-Time Features (Week 11)

### WebSocket Server
- [ ] Implement WebSocket endpoint in FastAPI
- [ ] Create connection manager for multiple clients
- [ ] Implement user presence tracking
- [ ] Add heartbeat/ping-pong for connection health
- [ ] Implement room/channel system for table subscriptions

### WebSocket Client
- [ ] Create WebSocket client in React
- [ ] Handle connection/disconnection/reconnection
- [ ] Implement message queue for offline messages
- [ ] Add reconnection backoff strategy
- [ ] Create hooks for subscribing to tables

### Real-Time Updates
- [ ] Broadcast table updates to all connected clients
- [ ] Update UI automatically when data changes
- [ ] Show "new data available" notifications
- [ ] Implement optimistic updates for better UX
- [ ] Handle concurrent edit conflicts

### Record Locking
- [ ] Implement record locking on edit
- [ ] Show "locked by user X" indicators
- [ ] Auto-release locks on disconnect
- [ ] Add lock timeout (5 minutes)
- [ ] Show conflict warnings

### User Presence
- [ ] Show online users list
- [ ] Display "User X is viewing Y" indicators
- [ ] Show typing indicators on forms
- [ ] Add user avatars/initials

### Testing
- [ ] Test multi-user scenarios
- [ ] Test connection drops and recovery
- [ ] Test concurrent edits
- [ ] Test lock behavior
- [ ] Load test with 5-10 concurrent users

**Deliverable:** Real-time collaborative features for multi-user access.

---

## Phase 6: Integration & Testing (Weeks 12-13)

### Integration Tests
- [ ] Test complete import workflow
- [ ] Test complete matching workflow
- [ ] Test manual override workflow
- [ ] Test concurrent user scenarios
- [ ] Test database transactions and rollbacks
- [ ] Test error recovery

### End-to-End Tests (Playwright)
- [ ] Test student import flow
- [ ] Test application import flow
- [ ] Test faculty ranking import flow
- [ ] Test matching execution flow
- [ ] Test manual assignment adjustments
- [ ] Test export functionality
- [ ] Test error scenarios

### Performance Testing
- [ ] Benchmark import with 150 applications
- [ ] Benchmark matching algorithm speed
- [ ] Test database query performance
- [ ] Optimize slow queries
- [ ] Add database indexes if needed
- [ ] Profile and optimize frontend rendering

### Fall 2024 Validation Test
- [ ] Import all Fall 2024 historical data
- [ ] Run complete matching workflow
- [ ] Compare results to actual Fall 2024 assignments
- [ ] **PASS CRITERION: every F24-placed student gets placed somewhere qualifying (coverage)**. Identity-match % is reported as a diagnostic only.
- [ ] Document any discrepancies
- [ ] Tune algorithm if needed
- [ ] Re-run until target achieved

### Bug Fixes
- [ ] Fix all critical bugs
- [ ] Fix all high-priority bugs
- [ ] Address performance issues
- [ ] Fix UI/UX issues
- [ ] Improve error messages

### Code Review
- [ ] Review all Python code for quality
- [ ] Review all TypeScript code for quality
- [ ] Ensure type hints everywhere
- [ ] Ensure proper error handling
- [ ] Check for code duplication
- [ ] Verify test coverage >90%
- [ ] Run security audit

**Deliverable:** Fully tested, optimized system ready for production use.

---

## Phase 7: Documentation & Deployment (Week 14)

### User Documentation
- [ ] Write installation guide
  - [ ] System requirements
  - [ ] Installation steps (Windows/Mac/Linux)
  - [ ] First-time setup
- [ ] Write user manual
  - [ ] Dashboard overview
  - [ ] Managing students
  - [ ] Managing courses
  - [ ] Importing data
  - [ ] Running matching
  - [ ] Manual adjustments
  - [ ] Generating reports
- [ ] Create video tutorials (optional)
  - [ ] Quick start (5 min)
  - [ ] Complete workflow (15 min)
  - [ ] Troubleshooting (5 min)

### Developer Documentation
- [ ] Write API documentation
  - [ ] All endpoints with examples
  - [ ] Request/response schemas
  - [ ] Error codes
- [ ] Document database schema
- [ ] Document matching algorithm
- [ ] Write code contribution guide
- [ ] Add inline code comments where needed

### Deployment Artifacts
- [ ] Create startup script (`start.sh` / `start.bat`)
- [ ] Create installation script
- [ ] Package Python dependencies (requirements.txt)
- [ ] Build production frontend bundle
- [ ] Create backup/restore scripts
- [ ] Write database migration guide

### Access Migration
- [ ] Write Access-to-SQLite migration script
- [ ] Test migration with actual Access database
- [ ] Create rollback procedure
- [ ] Document migration steps

### Testing on Fresh Machine
- [ ] Test installation on clean Windows machine
- [ ] Test installation on clean Mac
- [ ] Test installation on clean Linux machine
- [ ] Verify all dependencies install correctly
- [ ] Test complete workflow end-to-end

### Backup & Restore
- [ ] Implement automatic daily backups
- [ ] Create manual backup command
- [ ] Create restore from backup command
- [ ] Test backup/restore cycle
- [ ] Document backup procedures

### Training Materials
- [ ] Create training slides
- [ ] Prepare demo data set
- [ ] Write FAQ document
- [ ] Create troubleshooting guide

**Deliverable:** Complete documentation and deployment-ready system.

---

## Phase 8: Handoff (Week 15)

### Training Sessions
- [ ] Schedule training with Julie (current Access DB owner)
- [ ] Schedule training with Carter
- [ ] Schedule training with Graham
- [ ] Schedule training with Chad (Graham's staff counterpart)
- [ ] Conduct hands-on training session (2-3 hours)
  - [ ] System overview
  - [ ] Installation and setup
  - [ ] Data import workflow
  - [ ] Matching workflow
  - [ ] Manual adjustments
  - [ ] Generating reports
  - [ ] Troubleshooting common issues

### Parallel Run
- [ ] Set up parallel run with Access database
- [ ] Import same data into both systems
- [ ] Run matching in both systems
- [ ] Compare results side-by-side
- [ ] Document any differences
- [ ] Resolve discrepancies
- [ ] Re-run until results align

### Final Approval
- [ ] Get Julie's sign-off (legacy system owner)
- [ ] Get Carter's sign-off
- [ ] Get Graham's sign-off
- [ ] Address any final concerns
- [ ] Make final adjustments

### Knowledge Transfer
- [ ] Share all code repositories
- [ ] Share all documentation
- [ ] Provide contact for questions
- [ ] Offer 30-day support period

### Archive Old System
- [ ] Create final backup of Access database
- [ ] Document Access database location
- [ ] Archive old system (don't delete yet)
- [ ] Set reminder to delete after 1 year

**Deliverable:** System in production use with trained users.

---

## Success Criteria Checklist

### Functional Requirements
- [ ] All Excel imports work correctly
- [ ] All Excel exports generate proper format
- [ ] Matching algorithm produces stable assignments
- [ ] Fall 2024 coverage test passes (all historically-placed students get placed)
- [ ] Multi-user concurrent access works without conflicts
- [ ] Real-time updates work across users
- [ ] All CRUD operations work correctly

### Non-Functional Requirements
- [ ] Cross-platform (Windows, Mac, Linux)
- [ ] 90%+ test coverage
- [ ] All tests pass
- [ ] Import 150 applications in <10 seconds
- [ ] Matching completes in <5 seconds
- [ ] Database queries return in <500ms
- [ ] No data loss during concurrent access
- [ ] FERPA compliant with audit logging

### Usability Requirements
- [ ] Carter can install and run without help
- [ ] Graham can operate after <2 hours training
- [ ] Faculty feedback generation takes <5 minutes
- [ ] Matching review takes <30 minutes
- [ ] System can be handed off to successor

### Code Quality Requirements
- [ ] All code follows style guide (black, ruff, prettier)
- [ ] Type hints on all Python functions
- [ ] TypeScript strict mode passes
- [ ] No critical security vulnerabilities
- [ ] No hardcoded credentials
- [ ] Clear error messages
- [ ] Comprehensive logging

---

## Risk Mitigation

### High Risk Items
1. **Fall 2024 validation test** - Start early (Week 5)
2. **SQLite concurrent access** - Test thoroughly (Week 2)
3. **Excel format variations** - Get real samples (Week 0)
4. **Matching algorithm accuracy** - Extensive testing (Weeks 5-6)

### Contingency Plans
- If Fall 2024 test fails: Tune algorithm parameters and re-test
- If SQLite has issues: Consider PostgreSQL upgrade path
- If Excel import breaks: Add format detection and migration
- If performance issues: Add caching and optimize queries

---

## Notes for Implementation

**Start immediately:**
- Get historical Fall 2024 data
- Get sample Excel files from last cycle
- Clarify any ambiguous requirements

**Don't skip:**
- Testing (especially Fall 2024 validation)
- Documentation (future maintainers will thank you)
- Code quality checks (prevents technical debt)

**Can adjust:**
- UI polish (function over form initially)
- Optional features (focus on core first)
- Advanced real-time features (can be Phase 2)
