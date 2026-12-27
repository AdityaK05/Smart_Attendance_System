# SmartAttend

SmartAttend is a face-recognition college attendance system. A teacher scans the room with one photo, reviews any unclear faces on a desk grid, and saves. Students see their attendance, **bunk meter**, and can raise mistakes from their phone.

- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL with `pgvector`, InsightFace (`buffalo_l`), PyJWT
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4
- **Roles:** `primary_admin`, `hod`, `teacher`, `student`

## Quick Start (One Command)

```bash
cp .env.example .env
# Edit .env and set a strong JWT_SECRET_KEY (>= 32 chars) and POSTGRES_PASSWORD
docker compose up --build
```

- **Frontend:** `http://localhost:5173`
- **API:** `http://localhost:8000`
- **Health:** `http://localhost:8000/health` and `http://localhost:8000/health/ready`

## Local Development (Without Docker)

### Backend (Python 3.12)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Bootstrap the first admin account:
```bash
ADMIN_EMAIL=admin@example.edu ADMIN_PASSWORD='ChangeMeNow123!' python -m app.scripts.create_admin
```

Run backend tests (no `PYTHONPATH` needed):
```bash
pytest
```

### Frontend (Node 22+)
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

## Security Highlights

- Refuses to start when `JWT_SECRET_KEY` is missing, default, or shorter than 32 characters.
- Short-lived access tokens kept **in memory only**; rotating refresh tokens stored in `HttpOnly` `Secure` cookies with double-submit CSRF protection (`X-CSRF-Token`).
- Tokens are immediately revoked on logout, password change, password reset, and deactivation via `token_version` + `refresh_tokens`.
- Account + IP rate limiting with optional Redis backend (`REDIS_URL`) and `TRUSTED_PROXIES` header validation.
- Strict image validation (MIME, size, real decode, min/max dimensions) and generic error messages on biometric endpoints.
- Cross-department student transfers require approval from the receiving HOD.
- CSV exports escape spreadsheet formulas (`=`, `+`, `-`, `@`); PDF exports use a Unicode TTF font.
- API docs (`/docs`, `/redoc`) are disabled when `APP_ENV=production`.
- Docker images run as non-root users.

## Face Attendance & Privacy

- **Consent & Opt-Out:** Students accept a versioned biometric consent screen before enrolment, can opt out (manual attendance only), and can delete their face data at any time.
- **Re-enrolment Approval:** Updating an enrolled face requires teacher or HOD approval.
- **Duplicate Check:** Rejects enrolments closely matching another active student.
- **Minimum 3 Good Frames & Liveness:** Passive blur/brightness/texture checks and inter-frame motion check during enrolment.
  - **Honest limitation:** Passive heuristics detect static photos and blurry frames, **not** high-resolution video replays, 3D masks, or determined spoofing. Always confirm uncertain (`Please check`) matches in class.
- **pgvector Cosine Search & One-to-One Matching:** Uses HNSW index on `face_embeddings(embedding)` in PostgreSQL so each detected face maps to at most one student.
- **Retention Job:** Run periodically to delete embeddings for removed students and expired inactive vectors:
  ```bash
  python -m app.scripts.retention_cleanup
  ```
- **Threshold Tuning:** Evaluate FAR/FRR on your own labeled dataset:
  ```bash
  python scripts/tune_threshold.py path/to/dataset
  ```

## InsightFace Model License Notice

The backend uses the InsightFace library and pretrained `buffalo_l` model weights. Per InsightFace's upstream licensing, the **pretrained models (`buffalo_l`) are released for non-commercial research purposes only**. If deploying SmartAttend commercially or institution-wide, review the upstream InsightFace license or substitute a commercially licensed face-embedding model.

## Database Backups

Example PostgreSQL backup & restore commands:
```bash
# Backup
pg_dump -Fc -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" "$POSTGRES_DB" > smartattend_$(date +%F).dump

# Restore
pg_restore -c -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" smartattend_YYYY-MM-DD.dump
```

## Project Structure

```
app/
  api/          FastAPI routers (auth, admin, hod, face, attendance, analytics, reports, academics)
  core/         config, database, deps, logging, rate_limit, security
  models/       SQLAlchemy models (including pgvector embeddings, refresh tokens, holidays, corrections)
  schemas/      Strict Pydantic v2 request/response schemas
  services/     face_service, analytics_service, report_service, email_service, audit
  scripts/      create_admin, seed_demo_data (DEMO_MODE only), retention_cleanup
  utils/        zoneinfo timezone helpers
alembic/        Database migrations (with pgvector HNSW index)
frontend/       React 19 + TypeScript + Vite + Tailwind v4 SPA
scripts/        tune_threshold and benchmark scripts
tests/          Backend pytest suite
.github/        CI workflow (ruff, pytest with pgvector, build, lint, audits)
```

## Configuration You Must Supply for Production

1. Production domain (`FRONTEND_URL`, `VITE_SITE_URL`, `CORS_ORIGINS`, `COOKIE_DOMAIN`).
2. `JWT_SECRET_KEY` (random >= 32 chars), `POSTGRES_PASSWORD`, `COOKIE_SECURE=true`, `APP_ENV=production`.
3. SMTP credentials (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) for password reset emails.
4. Optional `REDIS_URL` and `TRUSTED_PROXIES` for multi-worker deployments behind a reverse proxy.
