# SmartAttend

SmartAttend is a face-recognition college attendance system. A teacher scans the room with one photo (or uploads a class photo), reviews any unclear faces on a desk grid, and saves. Students see their overall and subject-wise attendance, **bunk meter**, and can raise mistakes from their phone.

- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL with `pgvector`, InsightFace (`buffalo_l`), PyJWT
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4 (desktop-first classroom design with light cream default & dark theme)
- **Roles:** `primary_admin`, `hod`, `teacher`, `student`

---

## Architecture

```text
React 19 + TypeScript (Vite / Tailwind v4)
        │  HTTPS REST + Bearer access token (in-memory)
        │  HttpOnly Secure refresh cookie + X-CSRF-Token
        ▼
FastAPI Backend (app/)
  ├─ Routers: auth, admin, hod, face, attendance, analytics, reports, academics
  ├─ Services: face_service (InsightFace), analytics_service, report_service, email_service, audit
  ├─ Security: PyJWT, bcrypt, IP+account rate limiter (Redis-optional), strict Pydantic schemas
  └─ ThreadPoolExecutor for off-event-loop face inference
        │
        ▼
PostgreSQL 16 + pgvector
  ├─ Relational tables (departments, users, profiles, assignments, sessions, records, disputes, ...)
  └─ face_embeddings.embedding VECTOR(512) with HNSW cosine index
```

### Key Workflows

1. **Authentication:** Login returns a short-lived JWT access token (held strictly in memory) and sets a rotating `HttpOnly` `Secure` refresh cookie plus a double-submit `csrf_token` cookie. Logout, password change, password reset, and deactivation revoke active tokens immediately via `token_version` and `refresh_tokens`.
2. **Face Enrolment (Student):** Students review and accept a versioned biometric consent screen (or opt out for manual attendance). Enrolment requires at least 3 clear single-face frames with passive blur/brightness/texture and inter-frame motion checks, rejects faces matching another active student, and stores only the normalized 512-d embedding — **raw images are never persisted**. Re-enrolment requires teacher or HOD approval, and students can delete their face data at any time.
3. **Attendance Marking (Teacher):** Creating a session pre-populates `absent` records for active students in the department/semester/section (enforcing `teacher_assignments` when configured). Scanning a frame runs InsightFace off the event loop, searches active embeddings with `pgvector` cosine distance, applies one-to-one matching (one face → one student), marks confident matches `present`, flags uncertain matches as `Please check`, and supports manual toggles (`present`, `absent`, `late`, `excused`), Undo, continuous scan, and class photo upload.
4. **Same-Day Rule & Corrections:** Edits are allowed only on the session's calendar date in `APP_TIMEZONE`. After that day, teachers submit correction requests requiring HOD approval with reason and audit entry.
5. **Student Bunk Meter:** Shows the number of future classes a student can miss while staying at or above 75% (never negative); when below 75%, shows how many consecutive classes they must attend to recover.
6. **Transfers & Governance:** Cross-department student transfers remain `pending` until approved by the receiving department's HOD. Every sensitive action is written to `audit_logs`.

---

## Database Schema

All schema changes are managed with Alembic (`alembic/versions/`):

| Table | Purpose |
| --- | --- |
| `departments` | College departments (`name`, unique `code`). |
| `users` | Accounts for all 4 roles, `department_id`, `is_active`, `must_change_password`, `token_version`. |
| `student_profiles` | Student USN, name, semester, section, status, biometric consent version/timestamp, `face_opted_out`. |
| `teacher_profiles` | Teacher employee ID and name. |
| `teacher_assignments` | Assigns teachers to specific class contexts (department, semester, section, optional subject). |
| `subjects`, `timetables` | Department subjects and weekly schedules. |
| `class_sessions` | Attendance sessions with `subject_id`, `period_number`, `date`, `status` (`active` / `submitted`). |
| `attendance_records` | Per-student records (`present`, `absent`, `late`, `excused`), `marking_method`, `confidence_score`, `needs_review`. |
| `face_embeddings` | Active/inactive 512-d `VECTOR(512)` embeddings indexed with HNSW (`vector_cosine_ops`). |
| `face_reregistration_requests` | Pending/approved/rejected face update requests. |
| `student_transfers` | Transfer requests with receiving-HOD approval workflow (`pending` / `approved` / `rejected`). |
| `attendance_disputes` | Student-raised disputes on absent marks and resolutions. |
| `attendance_correction_requests` | Post-day teacher correction requests requiring HOD approval. |
| `holidays` | College-wide or department-specific holidays. |
| `notifications` | In-app notifications including 75% shortage alerts and dispute updates. |
| `audit_logs` | Immutable action trail (secrets/passwords stripped). |
| `password_reset_tokens`, `refresh_tokens` | SHA-256 hashed single-use reset tokens and rotating refresh token families. |

---

## API Overview

- **Health:** `GET /health`, `GET /health/ready`
- **Auth (`/auth`):** `POST /login`, `POST /refresh`, `POST /logout`, `POST /first-time-signup`, `POST /change-password`, `POST /forgot-password`, `POST /reset-password`, `GET /me`
- **Admin (`/admin`):** Departments CRUD, HODs CRUD/activate/deactivate/reset-password/remove, `GET /audit-logs`
- **HOD (`/hod`):** `GET /departments`, Teachers CRUD/activate/deactivate/reset-password, Teacher Assignments CRUD, Students CRUD/reset-password/import-csv/remove, Transfers request/list/approve/reject
- **Face (`/face`):** `GET /student/status`, `POST /student/consent`, `DELETE /student/data`, `POST /student/register`, `POST /student/reregister`, `POST /student/reregister-request`, `GET/POST /reregister-requests/{id}/approve|reject`, `POST /test-recognition`
- **Attendance (`/attendance`, `/student`):** `GET /my-assignments`, `POST /sessions`, `GET /sessions/today`, `GET /sessions/{id}`, `POST /sessions/{id}/recognize-frame`, `PATCH /sessions/{id}/records/{student_id}`, `POST /sessions/{id}/submit`, Correction Requests CRUD/approve/reject, `GET /student/attendance`
- **Analytics (`/analytics`):** `GET /student`, `GET /teacher`, `GET /hod`, `GET /admin`
- **Reports (`/reports`):** CSV & PDF exports per role (CSV formula-injection escaped; Unicode TTF font in PDFs)
- **Academics & Ops:** `/subjects`, `/timetable`, `/holidays`, `/disputes`, `/notifications`

Interactive docs (`/docs`, `/redoc`) are disabled when `APP_ENV=production`.

---

## Quick Start

### Docker Compose (One Command)

```bash
cp .env.example .env
# Edit .env and set a strong JWT_SECRET_KEY (>= 32 random chars) and POSTGRES_PASSWORD
docker compose up --build
```

- Frontend: `http://localhost:5173`
- API: `http://localhost:8000`

### Local Development

**Backend (Python 3.12):**
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Bootstrap the first admin:
```bash
ADMIN_EMAIL=admin@example.edu ADMIN_PASSWORD='ChangeMeNow123!' python -m app.scripts.create_admin
```

Demo seed (runs only when `DEMO_MODE=true`; all credentials read from env):
```bash
DEMO_MODE=true DEMO_ADMIN_EMAIL=... DEMO_ADMIN_PASSWORD=... python -m app.scripts.seed_demo_data
```

Tests and lint (no `PYTHONPATH` needed):
```bash
pytest
ruff check app scripts tests
```

**Frontend (Node 22+):**
```bash
cd frontend
cp .env.example .env.development
npm ci
npm run dev
```

Build and lint:
```bash
npm run build
npm run lint
```

---

## Security & Privacy

- Refuses to start if `JWT_SECRET_KEY` is missing, default, or under 32 characters, or if `APP_ENV=production` has `COOKIE_SECURE=false`.
- Account + IP rate limiting with optional Redis backend (`REDIS_URL`) and `TRUSTED_PROXIES` header parsing.
- Strict CORS (no wildcard `*` when credentials are enabled).
- Security headers on API and frontend host: `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(self)`.
- Docker containers run as non-root users.
- **Liveness limitation (honest note):** Passive blur/brightness/texture and inter-frame motion checks reject obvious static photos and blurry frames, **not** high-resolution video replays, 3D masks, or determined spoofing. Teachers should visually verify `Please check` matches.
- **Retention job:** `python -m app.scripts.retention_cleanup` deletes embeddings for removed students and expired inactive records.
- **Threshold tuning:** `python scripts/tune_threshold.py path/to/dataset` computes FAR/FRR/F1 across cosine thresholds.

## InsightFace Model License Notice

The backend uses InsightFace and the pretrained `buffalo_l` model weights. Upstream InsightFace states that **`buffalo_l` pretrained models are for non-commercial research use only**. Review the upstream license or swap in a commercially licensed face-embedding model before commercial deployment.

## Operations & Backups

```bash
# Backup PostgreSQL
pg_dump -Fc -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" "$POSTGRES_DB" > smartattend_$(date +%F).dump

# Restore PostgreSQL
pg_restore -c -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" smartattend_YYYY-MM-DD.dump
```

Required production environment variables: `APP_ENV=production`, `JWT_SECRET_KEY`, `POSTGRES_*` or `DATABASE_URL`, `CORS_ORIGINS`, `FRONTEND_URL`, `VITE_API_URL`, `VITE_SITE_URL`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE` (`lax` same-site or `none` cross-site), optional `SMTP_*`, `REDIS_URL`, and `TRUSTED_PROXIES`.

## Project Structure

```text
app/
  api/          FastAPI routers (auth, admin, hod, face, attendance, analytics, reports, academics)
  core/         config, database, deps, logging, rate_limit, security
  models/       SQLAlchemy models & enums
  schemas/      Strict Pydantic v2 schemas
  services/     face_service, analytics_service, report_service, email_service, audit
  scripts/      create_admin, seed_demo_data, retention_cleanup
  utils/        zoneinfo timezone helpers
alembic/        Alembic config and PostgreSQL + pgvector migrations
frontend/       React 19 + TypeScript + Vite + Tailwind v4 SPA
scripts/        tune_threshold.py
tests/          Backend pytest suite
.github/        GitHub Actions CI (ruff, Alembic, pytest w/ pgvector, build, lint, audits)
```
