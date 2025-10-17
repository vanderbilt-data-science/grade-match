# Grader Assignment System - Project Overview

## Purpose
Replace a fragile Microsoft Access database with a local, cross-platform grader assignment system that handles ~150 grader assignments per semester with concurrent multi-user access.

## Key Requirements
- **Local deployment** - no cloud dependencies
- **Cross-platform** - Windows, Mac, Linux
- **Multi-user concurrent access** - multiple staff editing simultaneously
- **FERPA-compliant** - secure student data handling with audit logging
- **Excel integration** - import/export for existing workflows
- **Automated matching** - stable matching algorithm for assignments
- **Production-ready** - robust, well-tested code

## Technology Stack

### Backend
- **Language:** Python 3.11+
- **Framework:** FastAPI
- **Database:** SQLite with WAL mode (concurrent access)
- **ORM:** SQLAlchemy 2.0
- **Task Queue:** In-process threading (no external dependencies)
- **Excel Processing:** openpyxl, pandas

### Frontend
- **Framework:** React 18 + TypeScript
- **UI Library:** shadcn/ui (Tailwind CSS)
- **State Management:** TanStack Query (React Query)
- **Build Tool:** Vite

### Testing
- **Backend:** pytest, pytest-cov, pytest-asyncio
- **Frontend:** Vitest, React Testing Library
- **E2E:** Playwright

### Code Quality
- **Python:** black, ruff, mypy
- **TypeScript:** ESLint, Prettier
- **Pre-commit hooks**

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User's Computer                          │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │              Frontend (React SPA)                   │    │
│  │  Runs in browser: http://localhost:8000            │    │
│  └────────────────────────────────────────────────────┘    │
│                           ▲                                  │
│                           │ HTTP/WebSocket                   │
│                           ▼                                  │
│  ┌────────────────────────────────────────────────────┐    │
│  │         Backend (FastAPI Server)                    │    │
│  │  - REST API endpoints                               │    │
│  │  - WebSocket for real-time updates                 │    │
│  │  - Excel processing                                 │    │
│  │  - Matching algorithm                               │    │
│  │  - Business logic                                   │    │
│  └────────────────────────────────────────────────────┘    │
│                           ▲                                  │
│                           │ SQLAlchemy ORM                   │
│                           ▼                                  │
│  ┌────────────────────────────────────────────────────┐    │
│  │       SQLite Database (WAL mode)                    │    │
│  │  File: ~/grader_system/grader_hiring.db            │    │
│  │  - Concurrent read access                           │    │
│  │  - Serialized writes                                │    │
│  │  - Transaction support                              │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │         File Storage (Local Filesystem)             │    │
│  │  ~/grader_system/                                   │    │
│  │    ├── uploads/      (Excel imports)                │    │
│  │    ├── exports/      (Generated files)              │    │
│  │    ├── backups/      (Automatic backups)            │    │
│  │    └── logs/         (Application logs)             │    │
│  └────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## Network Share (Optional)
- Users can point to shared SQLite database
- Or sync database file via Dropbox/OneDrive
- Built-in conflict resolution for concurrent access

## Success Metrics

### Functional
- All Excel imports/exports work correctly
- Matching algorithm produces stable assignments
- 80%+ match with Fall 2024 historical data
- Multi-user concurrent access without conflicts
- Real-time updates across users

### Performance
- Import 150 applications in <10 seconds
- Matching completes in <5 seconds
- Database queries return in <500ms
- No data loss during concurrent access

### Quality
- 90%+ test coverage
- Cross-platform compatibility
- FERPA compliant with audit logging
- Clear error messages and logging

### Usability
- Carter can install and run without help
- Graham can operate after <2 hours training
- Faculty feedback generation takes <5 minutes
- Matching review takes <30 minutes
- System can be handed off to successor
