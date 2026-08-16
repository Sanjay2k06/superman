# AI Mock Interview Platform

A full-stack mock interview & test preparation platform built with **Django REST Framework**
(backend) and **React + Vite + Tailwind CSS** (frontend). Practice aptitude, technical, HR, and
coding tests, run live camera/microphone mock interviews, and get **real AI-generated feedback**
powered by the Claude API — scored on actual answer content, not just word count.

## Features

- **Authentication** — Signup, Login, Forgot Password (OTP-based), JWT session management with auto-refresh.
- **Dashboard** — Animated stats and quick-access cards to every module.
- **Take Test** — Aptitude, Technical, HR, and Coding categories, 80+ questions pulled from a real database (not hardcoded), auto-scored on submit.
- **Live Mock Interviews** — Camera/microphone permission flow with a working live preview, session timer, sequential questions, and stored responses.
- **AI-Powered Feedback** — Each completed interview is evaluated by Claude for communication, technical accuracy, and confidence, with specific strengths, weaknesses, and suggestions — not a generic score.
- **Results & History** — Combined, searchable/filterable table of every test and interview attempt.
- **Analytics** — Line/Bar/Pie charts (Recharts) for score trends over time.
- **Resume Module** — PDF upload, text extraction, parsed skills/education/projects, and a resume score with suggestions.
- **Profile** — Editable profile, picture upload, skills & education management.

## Tech Stack

**Backend:** Django 5, Django REST Framework, SimpleJWT, django-cors-headers, PyPDF2, Pillow, SQLite, Anthropic Claude API
**Frontend:** React 18, React Router v6, Axios, Tailwind CSS, Framer Motion, Recharts, react-icons, Vite

## Project Structure

```
mockinterview/
├── backend/                  Django REST API
│   ├── config/                 settings, urls, wsgi/asgi
│   ├── accounts/                custom user, JWT auth, signup/login/forgot-password
│   ├── profiles/                 profile + picture upload
│   ├── tests_module/             test categories, questions, attempts, scoring
│   ├── interviews/               interview sessions, responses, AI feedback (ai_feedback.py)
│   ├── results/                  aggregated results endpoints
│   ├── history/                  combined history with filters
│   ├── analytics/                chart-ready aggregated data
│   ├── resumes/                  PDF upload + parsing + scoring
│   ├── .env.example
│   ├── manage.py
│   └── requirements.txt
└── frontend/                  React app
    ├── src/
    │   ├── components/           Navbar, Sidebar, Card, Loader, ProtectedRoute
    │   ├── pages/                  Landing, Login, Signup, Dashboard, TakeTest, Interviews, Results, History, Analytics, Resume, Profile...
    │   ├── services/               axios API clients per module (JWT auto-refresh)
    │   ├── hooks/                   useCountUp, useMediaDevices (camera/mic)
    │   ├── context/                 AuthContext
    │   └── App.jsx / main.jsx
    ├── package.json
    └── vite.config.js
```

## Local Setup

### 1. Backend (Django)

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env            # then edit .env and add your ANTHROPIC_API_KEY

python manage.py makemigrations
python manage.py migrate
python manage.py seed_data      # loads 80+ test questions and 30+ interview questions
python manage.py createsuperuser
python manage.py runserver
```

Backend runs at **http://localhost:8000**. Admin panel at `/admin/`.

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at **http://localhost:5173** and proxies `/api` and `/media` requests to Django (see `vite.config.js`).

### 3. Using the App

1. Open http://localhost:5173 and sign up.
2. Explore the sidebar: Take Test, Interviews, Results, History, Analytics, Resume, Profile.
3. Start an interview — allow camera & microphone access, answer the questions, and finish the session.
4. View your AI-generated feedback on the Results page.
5. Upload a PDF resume on the Resume page for automatic parsing and scoring.

## AI Interview Feedback

Interview scoring (`backend/interviews/ai_feedback.py`) sends each question/answer pair to the
**Claude API** and asks for an honest, content-aware evaluation — not just answer length or
completion rate. It returns a structured score (communication, technical, confidence, overall)
plus specific strengths, weaknesses, and suggestions.

If `ANTHROPIC_API_KEY` is not set in `.env`, the app automatically falls back to a simple
completion-rate score instead of crashing, so the platform still runs end-to-end without a key —
useful for quick demos.

## Deployment Notes

This project deploys as two separate services. All config files needed are already in the repo.

### Backend → Render

1. Push your repo to GitHub (see steps below).
2. On [render.com](https://render.com): **New → Web Service** → connect your GitHub repo.
3. **Root Directory:** `backend`
4. **Build Command:** `bash build.sh`
5. **Start Command:** `gunicorn config.wsgi --log-file -` (already in `Procfile`, Render detects it automatically)
6. Add environment variables in Render's dashboard (Settings → Environment):
   - `SECRET_KEY` — generate a new random string, don't reuse the dev default
   - `DEBUG` — `False`
   - `ALLOWED_HOSTS` — your Render URL, e.g. `your-app.onrender.com`
   - `CORS_ALLOW_ALL_ORIGINS` — `False`
   - `CORS_ALLOWED_ORIGINS` — your Vercel frontend URL, e.g. `https://your-app.vercel.app`
   - `ANTHROPIC_API_KEY` — your Claude API key
   - `DATABASE_URL` — optional but recommended: create a free Render Postgres instance and paste its **Internal Database URL** here. SQLite works but gets wiped on every redeploy since Render's disk isn't persistent on the free tier.
7. Deploy. Render will run `build.sh` (installs deps, collects static files, runs migrations, seeds questions) then start the server.

### Frontend → Vercel

1. On [vercel.com](https://vercel.com): **New Project** → import the same GitHub repo.
2. **Root Directory:** `frontend`
3. **Build Command:** `npm run build` · **Output Directory:** `dist` (Vercel usually auto-detects Vite)
4. Add environment variable: `VITE_API_BASE_URL` = `https://your-backend.onrender.com/api`
5. Deploy. `vercel.json` in this repo already handles client-side routing (React Router) so page refreshes on non-root routes won't 404.

This keeps the whole deployment on free tiers — good for a resume/portfolio link.

## Notes on Forgot Password

For demo purposes (no email service configured), the `forgot-password` endpoint returns the OTP
directly in the API response (`demo_otp`). In production, wire this to Django's email backend or a
transactional email provider (SendGrid, SES, etc.) and remove the `demo_otp` field.
