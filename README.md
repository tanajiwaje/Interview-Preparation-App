# Interview Preparation App (Static-First, AI-Ready)

This project is a modular Flask web app designed for interview assessments.

## Current Phase
- Static-first UI and workflows
- Database-backed auth, roles (`admin` + `user`), master tables, assessments, attempts
- IST assessment scheduling and visibility
- Camera preview and speech transcript capture in browser
- One-question-at-a-time assessment flow with per-question timer
- Auto LLM/AI report generation per submitted attempt (question-wise + overall)

## Tech Stack
- Flask + Blueprints
- SQLAlchemy + Flask-Migrate
- WTForms
- HTML + CSS + jQuery + Bootstrap
- Optional local LLM: Ollama (free)

## Project Structure

```text
app/
  blueprints/
    auth/
    admin/
    assessment/
    dashboard/
  services/
    reporting.py
  static/
    css/
    js/
  templates/
  __init__.py
  config.py
  extensions.py
  models.py
run.py
requirements.txt
```

## Setup

1. Create venv and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Set environment variables:

```powershell
Copy-Item .env.example .env
```

3. Initialize database:

```powershell
flask --app run.py db init
flask --app run.py db migrate -m "initial schema"
flask --app run.py db upgrade
```

4. Seed demo data:

```powershell
flask --app run.py seed-demo
```

5. Run:

```powershell
flask --app run.py run --debug
```

## Free LLM Options (Local)

### Mode A: No model needed (fastest)
- Set in `.env`:

```env
LLM_BACKEND=heuristic
```

This gives deterministic scoring + confidence + estimated accuracy without installing LLM.

### Mode B: Free local Ollama model (recommended)
1. Install Ollama.
2. Pull a small model (8GB RAM friendly):

```powershell
ollama pull qwen2.5:3b-instruct
```

Alternatives:

```powershell
ollama pull llama3.2:3b
ollama pull phi3:mini
```

3. Set in `.env`:

```env
LLM_BACKEND=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b-instruct
LLM_TIMEOUT_SECONDS=45
```

4. Start Ollama and run Flask app.

## Scaling by System Specification
- 8GB RAM: `qwen2.5:3b-instruct`, `llama3.2:3b`, `phi3:mini`
- 16GB+ RAM: switch to bigger model in `.env` only, no code changes

```env
OLLAMA_MODEL=qwen2.5:7b-instruct
```

## Generated Report Fields
Each attempt now stores:
- Overall Score (%)
- Overall Confidence (%)
- Overall Estimated Accuracy (%)
- Question-wise: score/confidence/accuracy, summary, improvements
- Strengths, gaps, recommendations

Note: confidence and accuracy are estimated evaluator metrics, not absolute ground truth.

## Demo Login
- Admin: `admin@interviewapp.com` / `Admin@123`
- User: `demo@interviewapp.com` / `Password@123`

## Note
- If you already created a database with old schema, run migrations again.

## Documentation
- Technical: `TECHNICAL_DOCUMENTATION.md`
- User Guide: `USER_GUIDE.md`
- GitHub Push Steps: `GITHUB_PUSH.md`
