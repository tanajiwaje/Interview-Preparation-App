from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy.exc import IntegrityError, OperationalError
import json
from pathlib import Path
from urllib import error, request as urllib_request

from app.authz import admin_required
from app.extensions import db
from app.models import AppSetting, Assessment, AssessmentAttempt, AssessmentQuestion, Category, Question, User
from app.timeutils import now_ist_naive
from .forms import AISettingsForm, AssessmentForm, CategoryForm, QuestionForm


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _category_choices():
    return [(c.id, c.name) for c in Category.query.order_by(Category.name).all()]


def _get_setting(key: str, default_value: str) -> str:
    setting = AppSetting.query.filter_by(key=key).first()
    return setting.value if setting else default_value


def _upsert_setting(key: str, value: str) -> None:
    with db.session.no_autoflush:
        setting = AppSetting.query.filter_by(key=key).first()
    if setting:
        setting.value = value
    else:
        db.session.add(AppSetting(key=key, value=value))


def _upsert_settings(settings_map: dict[str, str]) -> None:
    keys = list(settings_map.keys())
    with db.session.no_autoflush:
        existing = AppSetting.query.filter(AppSetting.key.in_(keys)).all()
    existing_map = {item.key: item for item in existing}

    for key, value in settings_map.items():
        setting = existing_map.get(key)
        if setting:
            setting.value = value
        else:
            db.session.add(AppSetting(key=key, value=value))


def _paginate_query(query, page: int, per_page: int = 10):
    page = max(page, 1)
    total = query.order_by(None).count()
    pages = max((total + per_page - 1) // per_page, 1)
    if page > pages:
        page = pages
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    pagination = {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
        "has_prev": page > 1,
        "has_next": page < pages,
        "prev_num": page - 1,
        "next_num": page + 1,
    }
    return items, pagination


AI_PRESETS = {
    "safe_8gb": {
        "LLM_BACKEND": "ollama",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OLLAMA_MODEL": "qwen2.5:3b-instruct",
        "LLM_TIMEOUT_SECONDS": "60",
        "SPEECH_BACKEND": "browser",
        "SPEECH_MODEL_SIZE": "base",
    },
    "balanced": {
        "LLM_BACKEND": "ollama",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OLLAMA_MODEL": "llama3.2:3b",
        "LLM_TIMEOUT_SECONDS": "60",
        "SPEECH_BACKEND": "browser",
        "SPEECH_MODEL_SIZE": "base",
    },
    "high_quality": {
        "LLM_BACKEND": "ollama",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OLLAMA_MODEL": "qwen2.5:7b-instruct",
        "LLM_TIMEOUT_SECONDS": "90",
        "SPEECH_BACKEND": "browser",
        "SPEECH_MODEL_SIZE": "small",
    },
    "project_local": {
        "LLM_BACKEND": "llama_cpp",
        "LLAMA_CPP_MODEL_PATH": "",
        "LLAMA_CPP_N_CTX": "2048",
        "LLAMA_CPP_N_THREADS": "4",
        "LLM_TIMEOUT_SECONDS": "60",
        "SPEECH_BACKEND": "python_local",
        "SPEECH_MODEL_SIZE": "base",
    },
}


def _test_ollama_connection(base_url: str, model: str, timeout_seconds: int) -> tuple[bool, str]:
    base_url = (base_url or "http://127.0.0.1:11434").rstrip("/")
    try:
        req = urllib_request.Request(f"{base_url}/api/tags", method="GET")
        with urllib_request.urlopen(req, timeout=timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        return False, f"Ollama server not reachable: {exc}"

    model_names = {item.get("name", "") for item in payload.get("models", [])}
    if model not in model_names:
        return False, f"Ollama reachable but model '{model}' not found. Pull it first."

    return True, f"Ollama connection successful. Model '{model}' is available."


def _test_llama_cpp_connection(model_path: str, n_ctx: int, n_threads: int) -> tuple[bool, str]:
    if not model_path:
        return False, "Model path is required for llama_cpp backend."
    path = Path(model_path)
    if not path.exists():
        return False, f"Model file not found: {model_path}"
    if path.suffix.lower() != ".gguf":
        return False, "Model must be a .gguf file for llama.cpp backend."
    try:
        from llama_cpp import Llama  # type: ignore
    except Exception as exc:
        return False, f"llama-cpp-python is not installed in this venv: {exc}"

    try:
        llm = Llama(model_path=str(path), n_ctx=n_ctx, n_threads=n_threads, verbose=False)
        _ = llm("Say OK", max_tokens=3, temperature=0)
        return True, "llama.cpp loaded model successfully in this project environment."
    except Exception as exc:
        return False, f"Failed to load/test model: {exc}"


@admin_bp.route("/categories", methods=["GET", "POST"])
@login_required
@admin_required
def categories():
    form = CategoryForm()
    page = request.args.get("page", 1, type=int)

    if form.validate_on_submit():
        category = Category(name=form.name.data.strip(), is_active=form.is_active.data)
        db.session.add(category)
        try:
            db.session.commit()
            flash("Category created.", "success")
            return redirect(url_for("admin.categories"))
        except IntegrityError:
            db.session.rollback()
            flash("Category name already exists.", "danger")

    category_query = Category.query.order_by(Category.id.desc())
    category_list, pagination = _paginate_query(category_query, page, per_page=10)
    return render_template(
        "admin/categories.html",
        form=form,
        categories=category_list,
        pagination=pagination,
    )


@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_category(category_id):
    category = Category.query.get_or_404(category_id)
    form = CategoryForm(obj=category)

    if form.validate_on_submit():
        category.name = form.name.data.strip()
        category.is_active = form.is_active.data
        try:
            db.session.commit()
            flash("Category updated.", "success")
            return redirect(url_for("admin.categories"))
        except IntegrityError:
            db.session.rollback()
            flash("Category name already exists.", "danger")

    return render_template("admin/category_edit.html", form=form, category=category)


@admin_bp.route("/questions", methods=["GET", "POST"])
@login_required
@admin_required
def questions():
    form = QuestionForm()
    page = request.args.get("page", 1, type=int)
    form.category_id.choices = _category_choices()

    if request.method == "POST" and not form.category_id.choices:
        flash("Create a category first.", "warning")
        return redirect(url_for("admin.categories"))

    if form.validate_on_submit():
        question = Question(
            question_name=form.question_name.data.strip(),
            question_text=form.question_text.data.strip(),
            time_limit_seconds=form.time_limit_seconds.data,
            level=form.level.data,
            category_id=form.category_id.data,
            is_active=form.is_active.data,
        )
        db.session.add(question)
        db.session.commit()
        flash("Question created.", "success")
        return redirect(url_for("admin.questions"))

    question_query = Question.query.order_by(Question.id.desc())
    question_list, pagination = _paginate_query(question_query, page, per_page=10)
    return render_template(
        "admin/questions.html",
        form=form,
        questions=question_list,
        pagination=pagination,
    )


@admin_bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_question(question_id):
    question = Question.query.get_or_404(question_id)
    form = QuestionForm(obj=question)
    form.category_id.choices = _category_choices()

    if form.validate_on_submit():
        question.question_name = form.question_name.data.strip()
        question.question_text = form.question_text.data.strip()
        question.time_limit_seconds = form.time_limit_seconds.data
        question.level = form.level.data
        question.category_id = form.category_id.data
        question.is_active = form.is_active.data
        db.session.commit()
        flash("Question updated.", "success")
        return redirect(url_for("admin.questions"))

    return render_template("admin/question_edit.html", form=form, question=question)


@admin_bp.route("/assessments", methods=["GET", "POST"])
@login_required
@admin_required
def assessments():
    form = AssessmentForm()
    page = request.args.get("page", 1, type=int)
    form.category_id.choices = _category_choices()

    all_questions = Question.query.filter_by(is_active=True).order_by(Question.id).all()
    form.question_ids.choices = [
        (q.id, f"{q.question_name} ({q.level} | {q.time_limit_seconds}s)") for q in all_questions
    ]
    assessment_query = Assessment.query.order_by(Assessment.start_datetime.desc())

    def _render_assessment_page():
        assessment_list, pagination = _paginate_query(assessment_query, page, per_page=10)
        return render_template(
            "admin/assessments.html",
            form=form,
            assessments=assessment_list,
            pagination=pagination,
            all_questions=all_questions,
        )

    if form.validate_on_submit():
        start_datetime = now_ist_naive() if form.start_now.data else form.start_datetime.data
        if not start_datetime:
            flash("Please select assessment date and time in IST, or use Start Now.", "warning")
            return _render_assessment_page()

        if not form.question_ids.data:
            flash("Please select at least one question.", "warning")
            return _render_assessment_page()

        selected_question_categories = (
            db.session.query(Question.category_id).filter(Question.id.in_(form.question_ids.data)).distinct().all()
        )
        if any(item[0] != form.category_id.data for item in selected_question_categories):
            flash("Selected questions must belong to the chosen category.", "danger")
            return _render_assessment_page()

        total_question_seconds = (
            db.session.query(db.func.coalesce(db.func.sum(Question.time_limit_seconds), 0))
            .filter(Question.id.in_(form.question_ids.data))
            .scalar()
        )
        minimum_minutes = max(1, (total_question_seconds + 59) // 60)
        if form.duration_minutes.data < minimum_minutes:
            flash(
                f"Assessment duration must be at least {minimum_minutes} minutes for selected questions.",
                "danger",
            )
            return _render_assessment_page()

        assessment = Assessment(
            assessment_number=form.assessment_number.data.strip(),
            title=form.title.data.strip(),
            start_datetime=start_datetime,
            duration_minutes=form.duration_minutes.data,
            is_active=True if form.start_now.data else form.is_active.data,
            category_id=form.category_id.data,
        )
        db.session.add(assessment)
        db.session.flush()

        for index, question_id in enumerate(form.question_ids.data, start=1):
            db.session.add(
                AssessmentQuestion(
                    assessment_id=assessment.id,
                    question_id=question_id,
                    question_order=index,
                )
            )

        db.session.commit()
        flash("Assessment created.", "success")
        return redirect(url_for("admin.assessments"))

    return _render_assessment_page()


@admin_bp.route("/users")
@login_required
@admin_required
def users():
    page = request.args.get("page", 1, type=int)
    user_query = User.query.order_by(User.created_at.desc())
    user_list, pagination = _paginate_query(user_query, page, per_page=12)
    return render_template("admin/users.html", users=user_list, pagination=pagination)


@admin_bp.route("/attempts")
@login_required
@admin_required
def attempts():
    page = request.args.get("page", 1, type=int)
    attempt_query = AssessmentAttempt.query.order_by(AssessmentAttempt.created_at.desc())
    attempt_list, pagination = _paginate_query(attempt_query, page, per_page=12)
    return render_template("admin/attempts.html", attempts=attempt_list, pagination=pagination)


@admin_bp.route("/ai-settings", methods=["GET", "POST"])
@login_required
@admin_required
def ai_settings():
    form = AISettingsForm()

    if request.method == "GET":
        form.preset_profile.data = ""
        form.llm_backend.data = _get_setting("LLM_BACKEND", "heuristic")
        form.ollama_base_url.data = _get_setting("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        form.ollama_model.data = _get_setting("OLLAMA_MODEL", "qwen2.5:3b-instruct")
        form.llama_cpp_model_path.data = _get_setting("LLAMA_CPP_MODEL_PATH", "")
        try:
            form.llama_cpp_n_ctx.data = int(_get_setting("LLAMA_CPP_N_CTX", "2048"))
        except ValueError:
            form.llama_cpp_n_ctx.data = 2048
        try:
            form.llama_cpp_n_threads.data = int(_get_setting("LLAMA_CPP_N_THREADS", "4"))
        except ValueError:
            form.llama_cpp_n_threads.data = 4
        try:
            form.llm_timeout_seconds.data = int(_get_setting("LLM_TIMEOUT_SECONDS", "45"))
        except ValueError:
            form.llm_timeout_seconds.data = 45
        form.speech_backend.data = _get_setting("SPEECH_BACKEND", "browser")
        form.speech_model_size.data = _get_setting("SPEECH_MODEL_SIZE", "base")

    if form.validate_on_submit():
        action = (request.form.get("action") or "save").strip()

        if action == "apply_preset":
            preset = AI_PRESETS.get(form.preset_profile.data or "")
            if not preset:
                flash("Please select a valid preset profile.", "warning")
                return redirect(url_for("admin.ai_settings"))
            _upsert_settings(preset)
            try:
                db.session.commit()
            except OperationalError:
                db.session.rollback()
                flash("Database is busy. Please retry in a few seconds.", "danger")
                return redirect(url_for("admin.ai_settings"))
            flash(f"Preset '{form.preset_profile.data}' applied.", "success")
            return redirect(url_for("admin.ai_settings"))

        if action == "test_connection":
            backend = (form.llm_backend.data or "heuristic").strip().lower()
            if backend == "heuristic":
                flash("Heuristic backend test passed. No model/API dependency required.", "success")
                return render_template("admin/ai_settings.html", form=form, presets=AI_PRESETS)

            if backend == "ollama":
                ok, message = _test_ollama_connection(
                    (form.ollama_base_url.data or "").strip() or "http://127.0.0.1:11434",
                    (form.ollama_model.data or "").strip() or "qwen2.5:3b-instruct",
                    form.llm_timeout_seconds.data or 45,
                )
            else:
                ok, message = _test_llama_cpp_connection(
                    (form.llama_cpp_model_path.data or "").strip(),
                    form.llama_cpp_n_ctx.data or 2048,
                    form.llama_cpp_n_threads.data or 4,
                )
            flash(message, "success" if ok else "danger")
            return render_template("admin/ai_settings.html", form=form, presets=AI_PRESETS)

        _upsert_settings(
            {
                "LLM_BACKEND": form.llm_backend.data.strip(),
                "OLLAMA_BASE_URL": (form.ollama_base_url.data or "").strip() or "http://127.0.0.1:11434",
                "OLLAMA_MODEL": (form.ollama_model.data or "").strip() or "qwen2.5:3b-instruct",
                "LLAMA_CPP_MODEL_PATH": (form.llama_cpp_model_path.data or "").strip(),
                "LLAMA_CPP_N_CTX": str(form.llama_cpp_n_ctx.data or 2048),
                "LLAMA_CPP_N_THREADS": str(form.llama_cpp_n_threads.data or 4),
                "LLM_TIMEOUT_SECONDS": str(form.llm_timeout_seconds.data),
                "SPEECH_BACKEND": form.speech_backend.data.strip(),
                "SPEECH_MODEL_SIZE": form.speech_model_size.data.strip(),
            }
        )
        try:
            db.session.commit()
        except OperationalError:
            db.session.rollback()
            flash("Database is busy. Please retry in a few seconds.", "danger")
            return redirect(url_for("admin.ai_settings"))
        flash("AI settings saved successfully.", "success")
        return redirect(url_for("admin.ai_settings"))

    return render_template("admin/ai_settings.html", form=form, presets=AI_PRESETS)
