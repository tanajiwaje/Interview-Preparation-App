# Technical Documentation

## 1. Project Overview
Interview Preparation App is a modular Flask web application for conducting scheduled interview assessments with role-based access (`admin`, `user`).

Current capabilities include:
- Authentication (register/login/logout)
- Master data management (categories, questions, assessments)
- Scheduled assessments with IST-based visibility rules
- Question-wise answer capture, transcript capture, and per-question video upload
- AI/LLM-based report generation with score/confidence/accuracy KPIs
- Admin-level AI backend and speech backend controls

## 2. Technology Stack
- Backend: Flask 3.x, SQLAlchemy, Flask-Migrate, Flask-Login, WTForms
- Frontend: Jinja2 templates, Bootstrap 5, custom CSS, vanilla JS + jQuery
- Database: SQLite (default)
- AI engines:
  - Heuristic evaluator (built-in)
  - Ollama local model (optional)
  - llama.cpp (`llama-cpp-python`) local model (optional)
- Speech:
  - Browser Web Speech API
  - Python local Whisper (`faster-whisper`) optional
  - Manual mode (typed answers only)

## 3. Architecture
### 3.1 App layout
- `app/__init__.py`: app factory + CLI seed command
- `app/config.py`: app configuration
- `app/models.py`: ORM models
- `app/extensions.py`: SQLAlchemy/Migrate/Login manager
- `app/blueprints/*`: route modules grouped by domain
- `app/services/reporting.py`: AI evaluation + report formatting
- `app/services/speech.py`: local speech transcription service

### 3.2 Blueprints
- `auth`: login, register, logout
- `admin`: categories, questions, assessments, users, attempts, AI settings
- `assessment`: preparation, taking assessment, upload media, preview, records
- `dashboard`: role-based dashboard metrics

## 4. Data Model (high level)
- `User`: account + role
- `Category`: question grouping
- `Question`: interview question with time/level
- `Assessment`: scheduled test window + duration + category
- `AssessmentQuestion`: mapping/order of questions in assessment
- `AssessmentAttempt`: user attempt with overall KPIs + report
- `QuestionResponse`: per-question answer/transcript/video/KPI fields
- `AppSetting`: runtime configurable settings for AI and speech backends

## 5. Key Flows
### 5.1 Admin flow
1. Create categories and questions
2. Create assessment and select questions
3. Configure AI/speech backend in AI settings
4. Monitor attempts and reports

### 5.2 User flow
1. Login and view dashboard
2. Open/prepare available assessment
3. Answer question-by-question
4. Capture video and transcript
5. Submit and view report card

## 6. AI and Speech Backends
### 6.1 LLM backend (`LLM_BACKEND`)
- `heuristic`: no model, rule-based scoring
- `ollama`: external local server (`http://127.0.0.1:11434`)
- `llama_cpp`: in-project local inference using GGUF model

### 6.2 Speech backend (`SPEECH_BACKEND`)
- `browser`: Web Speech API in client browser
- `python_local`: server-side local transcription using `faster-whisper`
- `manual`: no automatic speech recognition

## 7. Pagination
Implemented for larger list pages:
- Admin: categories, questions, assessments, users, attempts
- User: my records

## 8. Security and Access Control
- Flask-Login session auth
- `admin_required` decorator for admin-only endpoints
- Attempt preview access is restricted to owner or admin

## 9. Local Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app run.py db upgrade
flask --app run.py seed-demo
flask --app run.py run --debug
```

## 10. Production Notes
- SQLite is fine for development/small deployments; use PostgreSQL for production.
- Run behind production WSGI (gunicorn/uwsgi/waitress) + reverse proxy.
- Use HTTPS for mobile camera/mic reliability.
- Add background job queue for heavier AI/STT workloads if scale increases.
