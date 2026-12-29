# SDC Vibe Coding & Vibe Analysis Bootcamp — Feedback & ML Advisory Platform

Full-stack admin feedback portal, public guest survey links (`/s/:slug` + downloadable QR codes), live analytics dashboard, and ML advisory engine built with **FastAPI + SQLAlchemy + scikit-learn/VADER** and **React + Vite + TypeScript + Tailwind CSS + Recharts**.

## Quick Start

### 1. Backend (FastAPI + ML Engine)

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\seed_demo_data.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite + Tailwind)

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Demo Credentials

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@sdcvibe.com` | `admin123` | Full access (surveys, links, QR, exports, ML runs, settings) |
| **Mentor / Viewer** | `mentor@sdcvibe.com` | `mentor123` | Read-only dashboard, feedback, and ML insights |

## Sample Public Guest Survey Links

- `/s/sdc-vibe-cohort-3` — Active main cohort survey (both tracks)
- `/s/vibe-coding-pulse` — Active pulse check (small sample, demonstrates cold-start ML badge)

## Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

```powershell
cd frontend
npm run build
```
