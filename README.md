# Inventory Management System for Retail Businesses

Web application for managing retail inventory: products and master data, direct goods receipts from suppliers, stock issues (sales, damaged/expired, internal use), per-warehouse stock with full movement history, stock count and adjustment, reports and audit logs.

MVP scope and business rules: [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md). Purchase Orders are **out of scope** for this version.

## Repository layout

```
.
├── backend/    FastAPI + PostgreSQL REST API      → see backend/README.md
├── frontend/   React + Vite single-page app       → see frontend/
└── docs/       Shared project documents (BA rules, frontend ↔ backend contract)
```

| Part | Stack |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, uv |
| Frontend | React, Vite, React Router, Axios, Tailwind CSS |

## Running locally

**Backend** — API at `http://127.0.0.1:8000/api/v1`, Swagger UI at `http://127.0.0.1:8000/docs`.
First-time setup (PostgreSQL user, database, `.env`) is described in [backend/README.md](backend/README.md).

```bash
cd backend
uv sync
uv run fastapi dev
```

**Frontend** — dev server at `http://localhost:5173` (already allowed by the backend's CORS settings).

```bash
cd frontend
npm install
npm run dev
```

## Documentation

| Document | Content | Owner |
|---|---|---|
| [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md) | Business rules, roles, MVP scope, open questions | BA |
| [docs/API_INTEGRATION_NOTES.md](docs/API_INTEGRATION_NOTES.md) | What the frontend needs from the API | Frontend |
| [backend/docs/api-conventions.md](backend/docs/api-conventions.md) | Agreed API shape: URLs, status codes, pagination, error format | Backend |

## Workflow

- `main` is always working code — never commit to it directly.
- One branch per task: `feature/...`, `fix/...`, `docs/...`, `chore/...`.
- Open a pull request; at least one teammate reviews before merging.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat(products): add create endpoint`.
- Never commit `.env` files, `node_modules/`, `.venv/` or build output.
