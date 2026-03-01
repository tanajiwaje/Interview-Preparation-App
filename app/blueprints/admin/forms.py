from flask_wtf import FlaskForm
from wtforms import BooleanField, DateTimeLocalField, IntegerField, SelectField, SelectMultipleField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange


class CategoryForm(FlaskForm):
    name = StringField("Category Name", validators=[DataRequired(), Length(max=120)])
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Save Category")


class QuestionForm(FlaskForm):
    question_name = StringField("Question Name", validators=[DataRequired(), Length(max=160)])
    question_text = TextAreaField("Question", validators=[DataRequired()])
    time_limit_seconds = IntegerField(
        "Time (seconds)", validators=[DataRequired(), NumberRange(min=30, max=1800)]
    )
    level = SelectField(
        "Level",
        validators=[DataRequired()],
        choices=[("Basic", "Basic"), ("Intermediate", "Intermediate"), ("Advanced", "Advanced")],
    )
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Save Question")


class AssessmentForm(FlaskForm):
    assessment_number = StringField("Assessment Number", validators=[DataRequired(), Length(max=50)])
    title = StringField("Title", validators=[DataRequired(), Length(max=200)])
    start_datetime = DateTimeLocalField(
        "Assessment Date & Time (IST)", format="%Y-%m-%dT%H:%M"
    )
    start_now = BooleanField("Start Now (Use current system IST time and make visible)")
    duration_minutes = IntegerField(
        "Assessment Time (minutes)", validators=[DataRequired(), NumberRange(min=5, max=240)]
    )
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    question_ids = SelectMultipleField("Select Questions", coerce=int)
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Create Assessment")


class AISettingsForm(FlaskForm):
    preset_profile = SelectField(
        "Preset Profile",
        choices=[
            ("", "Select preset"),
            ("safe_8gb", "8GB Safe"),
            ("balanced", "Balanced"),
            ("high_quality", "High Quality"),
        ],
        default="",
    )
    llm_backend = SelectField(
        "LLM Backend",
        choices=[
            ("heuristic", "Heuristic (No model)"),
            ("ollama", "Ollama (External local server)"),
            ("llama_cpp", "Project Local (llama.cpp in this venv)"),
        ],
        validators=[DataRequired()],
    )
    ollama_base_url = StringField("Ollama Base URL", validators=[Length(max=255)])
    ollama_model = StringField("Ollama Model", validators=[Length(max=120)])
    llama_cpp_model_path = StringField("LLM Model Path (.gguf)", validators=[Length(max=500)])
    llama_cpp_n_ctx = IntegerField(
        "llama.cpp Context Window",
        validators=[DataRequired(), NumberRange(min=512, max=8192)],
        default=2048,
    )
    llama_cpp_n_threads = IntegerField(
        "llama.cpp Threads",
        validators=[DataRequired(), NumberRange(min=1, max=32)],
        default=4,
    )
    llm_timeout_seconds = IntegerField(
        "LLM Timeout (seconds)",
        validators=[DataRequired(), NumberRange(min=5, max=300)],
        default=45,
    )
    speech_backend = SelectField(
        "Speech Recognition Backend",
        choices=[
            ("browser", "Browser Web Speech (Live)"),
            ("python_local", "Python Local Whisper (Server-side)"),
            ("manual", "Manual Only (No auto speech)"),
        ],
        validators=[DataRequired()],
        default="browser",
    )
    speech_model_size = SelectField(
        "Python Speech Model Size",
        choices=[
            ("tiny", "tiny (fastest)"),
            ("base", "base (balanced)"),
            ("small", "small (better quality)"),
        ],
        validators=[DataRequired()],
        default="base",
    )
    submit = SubmitField("Save AI Settings")
