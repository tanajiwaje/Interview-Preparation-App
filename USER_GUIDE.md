# User Guide

## 1. Login
1. Open the application URL.
2. Click `Login`.
3. Enter email and password.

## 2. User Role Guide

### Dashboard
After login, user lands on dashboard (`/`).
It shows:
- Total assessments
- Attended assessments
- Pending assessments
- Attempts and average score
- Active/upcoming assessments

### Start Assessment
1. Click `Prepare` on an active assessment.
2. Review instructions and selected questions.
3. Click `Start Assessment`.

### During Assessment
- Questions appear one-by-one with timers.
- You can type answers.
- Video capture is question-wise.
- Transcript behavior depends on admin speech setting:
  - Browser live speech
  - Python local transcription
  - Manual mode

### Submit and Review
1. Click `Submit Assessment`.
2. Open report preview.
3. View:
- Overall score/confidence/accuracy
- Question-wise report cards
- Question videos
- AI summary and improvements

### My Records
Open `My Records` to view all your attempts with KPIs and report previews.

## 3. Admin Role Guide

### Master Setup
1. Go to `Categories` and create categories.
2. Go to `Questions` and create/edit questions.
3. Go to `Assessments` and assign questions.

### AI Settings
Open `AI Settings` and configure:
- LLM backend (`heuristic`, `ollama`, `llama_cpp`)
- Speech backend (`browser`, `python_local`, `manual`)
- Model/runtime settings

Actions:
- `Apply Preset`
- `Test Connection`
- `Save AI Settings`

### Monitoring
Use:
- `Users` for user list
- `Attempts` for all attempt KPIs
- Dashboard for website-wide metrics and trends

### Regenerate Report
In attempt preview (admin view), click `Regenerate Report` to re-score without retaking assessment.

## 4. Common Troubleshooting

### Camera not opening on mobile
- Use HTTPS URL (ngrok).
- Allow camera/mic permissions in browser site settings.

### Speech transcript repeats words
- Ensure latest JS is loaded (hard refresh).
- Browser speech mode now appends final segments only.

### Ollama connection refused
- Ollama service is not running or not installed.
- Use `llama_cpp` or `heuristic` backend instead.

### Database locked
- Stop duplicate Flask server instances.
- Retry settings save after a few seconds.

## 5. Demo Credentials
- Admin: `admin@interviewapp.com / Admin@123`
- User: `demo@interviewapp.com / Password@123`
