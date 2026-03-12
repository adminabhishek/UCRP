# UCRP — Unified Complaint Routing Portal

UCRP is a **unified, multi-tenant grievance / complaint routing platform** designed for **state and city-level government deployments**. It provides:

- A **citizen-facing portal** to submit and track complaints
- A **staff/admin portal** to manage queues, departments, analytics, and routing outcomes
- A **FastAPI backend** with JWT auth, MongoDB persistence, rate-limiting, security headers, and optional Prometheus metrics

Repo: `adminabhishek/UCRP`

---

## Architecture

- **Backend**: `backend/`
  - Python 3.11 + FastAPI
  - MongoDB (Motor/PyMongo) + Beanie ODM
  - JWT authentication (`python-jose`, `passlib/bcrypt`)
  - Email notifications (SMTP via `fastapi-mail`)
  - Optional Prometheus metrics endpoint (`/metrics`)
  - Health endpoints (`/health`, `/ready`)

- **Frontend**: `frontend/`
  - React + TypeScript
  - Vite dev server (default: `5173`)
  - Connects to backend via `VITE_API_BASE_URL`

---

## Quick start (local development)

### Prerequisites
- Python **3.11**
- Node.js (recommended **18+**)
- MongoDB running locally or accessible via connection string

---

## 1) Backend setup

### Configure environment
```bash
cd backend
cp .env.example .env
```

Update values as needed (especially `MONGODB_URL` and `JWT_SECRET_KEY`).

### Install dependencies
```bash
cd backend
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows (PowerShell)
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### Run the backend
```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Backend should be available at:
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/ready`

> Note: Swagger/OpenAPI docs are available in non-production mode (development), typically at `http://127.0.0.1:8000/docs`.

### Seed initial data (optional)
The backend includes a seeder that creates sample states/cities/departments.
```bash
cd backend
python seed.py
```

---

## 2) Frontend setup

### Configure environment
```bash
cd frontend
cp .env.example .env
```

By default it points to:
- `VITE_API_BASE_URL=http://127.0.0.1:8000`

### Install and run
```bash
cd frontend
npm install
npm run dev
```

Frontend should be available at:
- `http://127.0.0.1:5173`

---

## Production (backend via Docker)

A production compose file is provided for the backend:

```bash
cd backend
# ensure backend/.env exists
docker compose -f docker-compose.prod.yml up -d --build
```

Health validation:
```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
curl http://127.0.0.1:8000/metrics
```

For operational guidance, see:
- `backend/OPERATIONS.md`
- `backend/PRODUCTION_CHECKLIST.md`

---

## Environment variables (high level)

Backend example: `backend/.env.example`
- App: `APP_NAME`, `APP_VERSION`, `ENVIRONMENT`, `DEBUG`, `LOG_LEVEL`
- MongoDB: `MONGODB_URL`, `MONGODB_DB_NAME`
- Auth/JWT: `JWT_SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`
- CORS/Hosts: `ALLOWED_ORIGINS`, `TRUSTED_HOSTS`
- Metrics: `METRICS_ENABLED`
- Rate limiting: `RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT_PER_MINUTE`

Frontend example: `frontend/.env.example`
- `VITE_API_BASE_URL`

---

## Common endpoints (backend)

- `GET /health` — liveness
- `GET /ready` — readiness (typically includes DB checks)
- `GET /metrics` — Prometheus metrics (when enabled)

---

## Development & quality

Backend tooling (see `backend/requirements.txt`):
- Lint: `ruff`
- Type check: `mypy`
- Tests: `pytest`, `pytest-asyncio`

---

## Security notes

- **Do not commit `.env` files**
- Rotate secrets before production deployment (JWT secret + DB credentials)
- In production:
  - set `ENVIRONMENT=production`
  - set strict `ALLOWED_ORIGINS` and `TRUSTED_HOSTS`
  - terminate HTTPS at a load balancer / reverse proxy

---

## License

This project is **proprietary**. See `LICENSE`.