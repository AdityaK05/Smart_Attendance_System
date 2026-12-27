# SmartAttend

Face-assisted college attendance: teachers scan a class, review uncertain matches, and submit attendance. Students track attendance, check their **bunk meter**, and dispute mistakes.

## At a glance

```mermaid
flowchart LR
  UI["React 19 · TypeScript · Tailwind v4"] -->|"HTTPS · access token + CSRF"| API["FastAPI · Python"]
  API --> AUTH["Auth · roles · audit"]
  API --> FACE["InsightFace · 512-d embeddings"]
  API --> DATA[("PostgreSQL 16 · pgvector")]
  FACE --> DATA
```

| Layer | Stack |
| --- | --- |
| Web app | React 19, TypeScript, Vite, Tailwind CSS v4 |
| API | FastAPI, SQLAlchemy 2, Pydantic, PyJWT |
| Data | PostgreSQL 16, pgvector, Alembic |
| Recognition | InsightFace `buffalo_l`, off-event-loop inference |

## How attendance works

```text
Teacher creates class → absent records are prepared → scan/upload class photo
    → confident faces marked present → teacher reviews unclear faces
    → teacher edits and submits → students view attendance or raise disputes
```

- Roles: `primary_admin`, `hod`, `teacher`, `student`; teacher assignments can restrict class access.
- Edits are allowed on the session date. Later corrections need HOD approval.
- Students need biometric consent to enrol; they can opt out or delete their face data.
- Only normalized face embeddings are stored—**raw enrolment images are not persisted**.
- Uncertain matches require human review. Passive checks do not prevent determined spoofing.

## Run locally

For either setup, copy `.env.example` to `.env` and set a strong `JWT_SECRET_KEY` (32+ random characters) and database password.

### Docker

```bash
docker compose up --build
```

Web app: <http://localhost:5173> · API: <http://localhost:8000>

### Development

Backend (Python 3.12; PostgreSQL with pgvector required):

```bash
python -m venv .venv
# Activate .venv for your shell
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Frontend (Node 22+):

```bash
cd frontend
cp .env.example .env.development
npm ci
npm run dev
```

Create the first administrator with `ADMIN_EMAIL` and `ADMIN_PASSWORD` set:

```bash
ADMIN_EMAIL=admin@example.edu ADMIN_PASSWORD='use-a-strong-password' python -m app.scripts.create_admin
```

## Privacy & security

- Short-lived access tokens stay in memory; rotating refresh tokens use secure HttpOnly cookies and CSRF protection.
- Production requires a strong `JWT_SECRET_KEY` and `COOKIE_SECURE=true`; configure CORS and trusted proxies explicitly.
- Rate limiting, security headers, token revocation, and audit logging protect sensitive operations.
- Run `python -m app.scripts.retention_cleanup` for retention cleanup.
- **Model license:** InsightFace states that pretrained `buffalo_l` weights are for non-commercial research use only. Check the upstream license before commercial deployment.

## Useful commands

```bash
pytest
ruff check app scripts tests
cd frontend && npm run build && npm run lint
```

See `.env.example` for configuration. API routes cover auth, administration, academics, face enrolment, attendance, analytics, reports, disputes, and notifications. Interactive API docs are disabled in production.
