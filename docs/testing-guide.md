# Testing Guide

## Backend Tests (Pytest + Django)
```bash
cd backend
pytest -v
pytest --cov=apps --cov-report=term-missing
```

## Security & Static Analysis (Backend)
```bash
cd backend
ruff check apps
bandit -r apps -ll
pip-audit -r requirements/base.txt
```

## Frontend Unit & Component Tests (Vitest + React Testing Library)
```bash
cd frontend
npm run test
```

## End-to-End Tests (Playwright)
Start the backend and frontend servers (with demo data seeded via `python manage.py seed_demo_data`), then run:
```bash
cd frontend
npm run test:e2e
```
