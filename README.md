# Grader Assignment System

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18+-61DAFB.svg)](https://reactjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0+-3178C6.svg)](https://www.typescriptlang.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A modern, FERPA-compliant system for assigning graduate students to grading positions using automated stable matching algorithms. Replaces legacy Microsoft Access database with a robust, multi-user web application.

## 🎯 Overview

This system manages the assignment of approximately 150 graduate students to grading positions each semester at Vanderbilt University's Computer Science department. It automates the complex matching process between student preferences and faculty requirements while respecting various constraints and qualifications.

### Key Features

- **Automated Matching**: Faculty-proposing Gale-Shapley algorithm produces stable, faculty-optimal assignments
- **Excel + REDCap Integration**: Import/export from existing systems (Kuali, OAS, REDCap)
- **Multi-User Access**: 2–5 staff share one server-hosted SQLite database (single writer; WAL for concurrent reads)
- **FERPA Compliant**: Two-zone ingestion, audit logging, and access controls
- **Manual Overrides**: Administrators can adjust automated assignments with justification
- **Rich Reporting**: Generate faculty feedback forms and assignment summaries
- *(Post-MVP)* **Real-Time Updates**: optional WebSocket live updates — deferred, not required for the twice-a-year batch workflow

## 📊 Success Metrics

**Primary Validation (Fall 2024 Coverage Test)**: When given Fall 2024 input data, the system places **every student who was placed in F24** into *some* qualifying assignment. The historical problem isn't who got which course — it's students falling through the cracks. We do **not** require assignment-identity match with F24; we require **placement coverage**. A secondary diagnostic reports % of identical assignments for tuning, but the pass/fail bar is coverage.

**Performance Targets**:
- Import 150 applications in <10 seconds
- Complete matching algorithm in <5 seconds
- Database queries return in <500ms
- 90%+ test coverage

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User's Computer                          │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │         React Frontend (Port 3000)                  │    │
│  │  • TypeScript + shadcn/ui                          │    │
│  │  • TanStack Query for state management             │    │
│  └────────────────────────────────────────────────────┘    │
│                           ↕ HTTP/WebSocket                   │
│  ┌────────────────────────────────────────────────────┐    │
│  │         FastAPI Backend (Port 8000)                 │    │
│  │  • REST API endpoints                               │    │
│  │  • WebSocket for real-time updates                 │    │
│  │  • Business logic & matching algorithm             │    │
│  └────────────────────────────────────────────────────┘    │
│                           ↕ SQLAlchemy ORM                   │
│  ┌────────────────────────────────────────────────────┐    │
│  │         SQLite Database (WAL mode)                  │    │
│  │  • Student records & applications                   │    │
│  │  • Course details & grades                          │    │
│  │  • Faculty rankings & assignments                   │    │
│  │  • FERPA-compliant audit log                        │    │
│  └────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **Git**

### Installation

```bash
# Clone the repository
git clone https://github.com/vanderbilt-data-science/grade-match.git
cd grade-match

# Backend setup
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Initialize database
alembic upgrade head

# Start backend server
uvicorn app.main:app --reload

# Frontend setup (in new terminal)
cd frontend
npm install
npm run dev
```

Access the application at `http://localhost:3000`

## 📁 Project Structure

```
grade-match/
├── backend/
│   ├── app/
│   │   ├── models/          # SQLAlchemy database models
│   │   ├── schemas/         # Pydantic validation schemas
│   │   ├── api/             # FastAPI route handlers
│   │   ├── services/        # Business logic & matching algorithm
│   │   ├── utils/           # Helper functions
│   │   ├── database.py      # Database configuration (WAL mode)
│   │   └── main.py          # FastAPI application entry
│   ├── tests/
│   │   ├── critical/        # Fall 2024 validation test
│   │   ├── integration/     # Workflow tests
│   │   └── performance/     # Performance benchmarks
│   ├── alembic/             # Database migrations
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Reusable UI components
│   │   ├── pages/           # Application pages
│   │   ├── lib/             # Utilities and API client
│   │   └── App.tsx          # Main application component
│   ├── package.json
│   └── vite.config.ts
└── docs/                    # Comprehensive documentation
    ├── 00-quick-start.md
    ├── 01-project-overview.md
    ├── 02-database-schema.md
    ├── 03-api-specification.md
    ├── 04-matching-algorithm.md
    ├── 05-excel-specification.md
    ├── 06-implementation-checklist.md
    ├── 07-ferpa-security.md
    └── 08-testing-strategy.md
```

## 🔄 Workflow

### Typical Semester Cycle

1. **Import Returning Graders (REDCap)** - Load the prior-year cohort that has signed up to return; these are processed *before* new-applicant matching and reduce the open-slot pool.
2. **Import New-Applicant Student Data (Kuali)** - Load new-applicant bio information.
3. **Import Applications** - Load student course preferences.
4. **Import Course Grades** - Load historical grades from OAS.
5. **Generate Faculty Feedback Forms** - Export Excel forms for each course (or accept rankings via the in-app UI — see `05-excel-specification.md`).
6. **Import Faculty Rankings** - Load completed faculty feedback.
7. **Prepare Matching Worksheet** - Build all valid student-course combinations.
8. **Run Matching Algorithm** - Execute stable matching on the remaining open slots.
9. **Review & Adjust** - Manual overrides if needed with justification.
10. **Send Offers (REDCap)** - Push offers; collect accept/decline responses.
11. **Re-match on Declines** - Any decline re-opens the slot; re-run matching for the affected courses until convergence.
12. **Finalize Assignments** - Lock in final decisions.
13. **Export Results** - Generate assignment summaries and reports.

## 🧮 Matching Algorithm

The system uses a **modified Gale-Shapley stable matching algorithm** with the following features:

### Student Preferences
- Ranked course choices (1st through 5th)
- Validated against course availability

### Faculty Preferences
- Rankings: 1 (Best), 2 (Acceptable), 3 (Not Suitable)
- Tiebreaking based on:
  - Course grade (A+ to F scale)
  - Overall GPA (0-4 scale × 10)
  - Student preference ranking

> Returning graders are **not** a tiebreaker. They go through a separate REDCap-based pre-process before new-applicant matching runs (see `04-matching-algorithm.md`).

### Hard Constraints
- `do_not_hire` flag exclusion
- Faculty rank 3 (not suitable) exclusion
- Course capacity limits
- Grade prerequisites

### Validation
- Stability verification (no blocking pairs)
- Metrics calculation (student/faculty satisfaction)
- **Fall 2024 coverage**: every student placed in F24 gets placed somewhere qualifying when F24 inputs are replayed (identity-match % is a diagnostic only)

## 📚 Documentation

Comprehensive documentation is available in the `/docs` directory:

- **[Quick Start Guide](docs/00-quick-start.md)** - Get up and running
- **[Project Overview](docs/01-project-overview.md)** - Architecture and requirements
- **[Database Schema](docs/02-database-schema.md)** - Complete data model
- **[API Specification](docs/03-api-specification.md)** - All endpoints documented
- **[Matching Algorithm](docs/04-matching-algorithm.md)** - Algorithm details and logic
- **[Excel Specification](docs/05-excel-specification.md)** - Import/export formats
- **[Implementation Checklist](docs/06-implementation-checklist.md)** - 15-week roadmap
- **[FERPA Security](docs/07-ferpa-security.md)** - Compliance requirements
- **[Testing Strategy](docs/08-testing-strategy.md)** - Test approach and coverage

## 🧪 Testing

```bash
# Run all backend tests
cd backend
pytest

# Run with coverage report
pytest --cov=app --cov-report=html

# Run critical Fall 2024 validation test
pytest tests/critical/

# Run frontend tests
cd frontend
npm test

# Run E2E tests
npm run test:e2e
```

### Critical Test: Fall 2024 Coverage

The most important test replays Fall 2024 inputs and validates **coverage**: every student who was placed in F24 gets placed somewhere qualifying. The historical failure mode is students falling through the cracks — not who got which course — so the pass/fail bar is coverage, not assignment identity. The "% identical to F24" figure is reported as a diagnostic only.

## 🔒 Security & Compliance

### FERPA Compliance
- Comprehensive audit logging of all data access
- Role-based access control (Admin, Coordinator, Faculty, Read-Only)
- PII encryption at rest for sensitive fields
- Secure file permissions and data handling
- 7-year audit log retention

### Data Protection
- Input validation on all endpoints (Pydantic schemas)
- SQL injection prevention (SQLAlchemy ORM)
- Secure file upload handling
- Generic error messages (no info leakage)

## 🛠️ Development

### Backend Development

```bash
cd backend
source venv/bin/activate

# Run development server with auto-reload
uvicorn app.main:app --reload

# Run linters
black app/
ruff check app/
mypy app/

# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head
```

### Frontend Development

```bash
cd frontend

# Development server
npm run dev

# Linting
npm run lint

# Type checking
npm run type-check

# Build for production
npm run build
```

## 📦 Deployment

### Local Deployment
System runs entirely on local machine - no cloud dependencies required.

### Multi-User Deployment
One designated machine runs the FastAPI server and owns the single SQLite file on its
**local disk**; other users connect over the LAN (`http://<host>:8000`). Writes are
serialized in that one process; WAL improves concurrent reads. **Do not** open the same
`.db` from multiple machines over a network/SMB share or sync it via Dropbox/OneDrive —
SQLite locking is unreliable over network filesystems and sync corrupts the file. See
`01-project-overview.md` → *Multi-User Access*. For HTTPS/TLS and authenticated identity,
use the FERPA-compliant AWS path.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Guidelines
- Write tests for all new features (90%+ coverage target)
- Follow Python style guide (black + ruff)
- Use TypeScript strict mode
- Update documentation for API changes
- Ensure FERPA compliance for data handling

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 👥 Authors

**Vanderbilt University Data Science Institute**

## 🙏 Acknowledgments

- Computer Science department for requirements and historical data
- **Julie Johnson** (Associate Dean for Academic Affairs) — current owner of the legacy Access database and primary domain expert
- **Carter Connolly** (CS financial coordinator) and **Graham** (faculty lead, taking over from Julie) for domain expertise and user testing
- **Chad** (Graham's staff counterpart) for ongoing operational handoff
- **Simon Lupin** (CCC) for early architecture review
- Student graders who will benefit from improved assignment process

## 📞 Support

For questions or issues:
- Create an issue in this repository
- Contact: Vanderbilt Data Science Institute
- Documentation: See `/docs` directory

## 🗺️ Roadmap

The driving constraint is the **Fall hiring cycle**: a usable MVP is needed in ~3 weeks, not 15. The phased plan below is the *post-MVP hardening tail*, not the path to first production use.

**MVP (3 weeks — Fall cycle target):**
- [x] Complete system specifications
- [ ] Week 1: Backend models + Excel ingestion for Kuali, OAS, REDCap returning graders
- [ ] Week 2: Matching algorithm passes Fall 2024 coverage test
- [ ] Week 3: Minimal UI (or REDCap/Qualtrics intake), offer/decline loop, parallel run with legacy Access DB

**Post-MVP hardening (timeline flexible):**
- [ ] Real-time multi-user features
- [ ] Comprehensive E2E test suite
- [ ] Documentation, deployment artifacts, training materials
- [ ] FERPA secure/unsecure-zone ingestion infrastructure (see `07-ferpa-security.md`)

---

**Built with ❤️ by Vanderbilt Data Science**
