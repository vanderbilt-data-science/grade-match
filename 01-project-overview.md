# Grader Assignment System - Project Overview

## Purpose
Replace a fragile Microsoft Access database with a local, cross-platform grader assignment system that handles ~150 grader assignments per semester with concurrent multi-user access.

## Key Requirements
- **Local deployment** - no cloud dependencies for MVP
- **Cross-platform** - Windows, Mac, Linux
- **Multi-user concurrent access** - 2–5 staff editing simultaneously (settled Oct 6, 2025)
- **FERPA-compliant** - secure student data handling with audit logging
- **Two-zone ingestion** - secure (real data) vs. unsecure (obfuscated samples) for handling format drift safely; see `07-ferpa-security.md`
- **Excel + REDCap integration** - Kuali Excel for new applicants, REDCap for returning graders and offer/accept/decline workflow
- **Automated matching** - stable matching algorithm for assignments
- **Production-ready** - robust, well-tested code

## Non-Goals (Deliberately Excluded)

Decided in Sep 5 + Sep 5 pt 2 working sessions — these integrations are intentionally **not** built, even if technically straightforward, to avoid triggering permission/approval processes that would delay delivery:

- **No Brightspace integration** of any kind
- **No HR system integration**; I-9 tracking stays manual
- **No SSO/SAML integration** for MVP (local authorized-users list is sufficient at 2–5 users)
- **No cloud deployment** for MVP (see deferred AWS option below)

A future contributor should not "helpfully" wire any of these up without re-checking with Julie/Carter — the non-integration is a feature, not an oversight.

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

## Multi-User Access (how concurrency actually works)

The 2–5 users do **not** each open the SQLite file directly. **One designated machine**
runs the FastAPI server process and owns the single `grader_hiring.db` on its **local
disk**; the other users point their browser at that machine over the LAN
(`http://<host>:8000`). All writes are serialized inside that one server process; SQLite
WAL improves concurrent reads. Set `PRAGMA busy_timeout` (e.g. 5000ms) for transient lock
retries. This is the direct replacement for the legacy "Access backend on a network drive
that both Macs mapped to" model.

**Do not** put the live `.db` on a network/SMB share opened by multiple processes, and
**do not** sync it via Dropbox/OneDrive: SQLite's locking is unreliable over network
filesystems, and file-sync clients copy the `.db`/`-wal`/`-shm` files out of sync, which
silently corrupts the database (this directly violates the "no data loss" success metric
below). If a shared *location* is required for FERPA reasons, keep the DB on the
Vanderbilt-attested network drive but still serve it through the single server process
(one writer) — or move to the FERPA-compliant AWS option below.

Trade-off: the designated host must be running during the hiring cycle. If that is
unacceptable, that is the concrete reason to take the AWS path.

## Deferred Deployment: AWS / Vanderbilt FERPA-compliant Hosting

Discussed Sep 5 (Carter: "we do have FERPA compliant... AWS. We absolutely have that"). Pivoted away for MVP because of the 3-week timeline and small user count, but this remains the natural production path. When the team is ready:
- Containerize the FastAPI backend + serve static React bundle
- Deploy to Vanderbilt's FERPA-compliant AWS tenancy (contact: VUIT)
- Switch authentication to Vanderbilt SSO/SAML
- Move SQLite to managed Postgres if user count exceeds ~10

## Success Metrics

### Functional
- All Excel + REDCap imports/exports work correctly
- Matching algorithm produces stable assignments
- **Fall 2024 coverage test passes**: every student placed in F24 gets placed somewhere qualifying when F24 inputs are replayed (assignment-identity match is diagnostic only)
- Multi-user concurrent access without conflicts (2–5 users)
- Real-time updates across users (post-MVP)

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
- Graham and Chad can operate after <2 hours training
- Faculty feedback generation takes <5 minutes
- Matching review takes <30 minutes
- System can be handed off to successor (Julie → Graham/Chad handoff is in progress)
