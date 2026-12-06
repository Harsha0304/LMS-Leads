# Installation Guide (Local Development)

## Prerequisites
- Python 3.12+
- Node.js 20+ & npm
- PostgreSQL 16 (or Docker Desktop)
- Redis 7 (for Celery worker & Beat)

## 1. Backend Setup
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements/dev.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver 0.0.0.0:8000
```

## 2. Celery Worker & Beat (Optional for local async reminders)
```bash
cd backend
celery -A config worker --loglevel=info
celery -A config beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

## 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
The frontend dev server runs at `http://localhost:5173` and proxies `/api` requests to `http://localhost:8000`.
