# Development Guide

## Prerequisites

- Python 3.11+
- Node.js 22+
- PostgreSQL 15+
- Redis 7+

## API

```bash
cd services/api
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

Health check: `GET http://localhost:8000/health`.

## Web

```bash
cd apps/web
npm install
npm run dev
```

The Vite development server proxies `/api` to the local API.

## Configuration

Copy `.env.example` to `.env` at the repository root and configure local services. Never commit populated environment files.

## Current scaffold limitations

The initial commit provides a project structure and health endpoint. Authentication, persistence, migrations, file storage, worker scheduling and production deployment must be implemented and tested in subsequent phases.
