import json
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.authz import admin_required
from app.extensions import db
from app.models import AppSetting, Assessment, AssessmentAttempt, QuestionResponse
from app.services.reporting import evaluate_attempt, format_report_text
from app.services.speech import transcribe_media_bytes
from app.timeutils import now_ist_naive


assessment_bp = Blueprint("assessment", __name__, url_prefix="/assessment")


def _save_question_video_bytes(video_bytes: bytes, attempt_or_user_id: int, question_id: int) -> str | None:
    if not video_bytes:
        return None
    relative_dir = Path("uploads") / "question_videos"
    target_dir = Path(current_app.root_path) / "static" / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"attempt_{attempt_or_user_id}_q_{question_id}_{uuid4().hex}.webm"
    output_file = target_dir / filename
    output_file.write_bytes(video_bytes)

    return str((relative_dir / filename).as_posix())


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


def _runtime_setting(key: str, default_value: str) -> str:
    setting = AppSetting.query.filter_by(key=key).first()
    return setting.value if setting and setting.value is not None else default_value


def _ordered_attempt_responses(attempt: AssessmentAttempt):
    response_by_qid = {r.question_id: r for r in attempt.responses}
    ordered_links = sorted(attempt.assessment.question_links, key=lambda x: x.question_order)
    ordered_responses = []
    for link in ordered_links:
        response = response_by_qid.get(link.question_id)
        if response:
            ordered_responses.append(response)
    return ordered_responses


def _build_eval_inputs_from_attempt(attempt: AssessmentAttempt):
    ordered_responses = _ordered_attempt_responses(attempt)
    eval_inputs = []
    for response in ordered_responses:
        eval_inputs.append(
            {
                "question_id": response.question_id,
                "question_name": response.question.question_name,
                "question_text": response.question.question_text,
                "answer_text": response.answer_text or "",
                "transcript_text": response.transcript_text or "",
            }
        )
    return eval_inputs, ordered_responses


def _apply_report_to_attempt(attempt: AssessmentAttempt, report_data: dict, ordered_responses: list[QuestionResponse]):
    attempt.score = report_data.get("overall_score_pct")
    attempt.overall_confidence = report_data.get("overall_confidence_pct")
    attempt.overall_accuracy = report_data.get("overall_accuracy_pct")
    attempt.generated_report = format_report_text(report_data)
    attempt.report_json = json.dumps(report_data)

    response_by_question_id = {r.question_id: r for r in ordered_responses}
    for question_report in report_data.get("question_reports", []):
        response = response_by_question_id.get(question_report.get("question_id"))
        if not response:
            continue
        response.score_pct = question_report.get("score_pct")
        response.confidence_pct = question_report.get("confidence_pct")
        response.accuracy_pct = question_report.get("accuracy_pct")
        response.ai_summary = question_report.get("summary")
        response.ai_improvements = "\n".join(question_report.get("improvements", []))


@assessment_bp.route("/<int:assessment_id>/upload-question-video", methods=["POST"])
@login_required
def upload_question_video(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    question_id = request.form.get("question_id", type=int)
    if not question_id:
        return jsonify({"error": "question_id is required"}), 400

    allowed_question_ids = {link.question_id for link in assessment.question_links}
    if question_id not in allowed_question_ids:
        return jsonify({"error": "question not part of this assessment"}), 400

    video_file = request.files.get("video_file")
    if not video_file:
        return jsonify({"error": "video_file is required"}), 400

    video_bytes = video_file.read()
    video_path = _save_question_video_bytes(video_bytes, current_user.id, question_id)
    if not video_path:
        return jsonify({"error": "could not save video"}), 400

    return jsonify({"video_path": video_path}), 200


@assessment_bp.route("/<int:assessment_id>/transcribe-question", methods=["POST"])
@login_required
def transcribe_question(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    question_id = request.form.get("question_id", type=int)
    if not question_id:
        return jsonify({"ok": False, "error": "question_id is required"}), 400

    allowed_question_ids = {link.question_id for link in assessment.question_links}
    if question_id not in allowed_question_ids:
        return jsonify({"ok": False, "error": "question not part of this assessment"}), 400

    speech_backend = _runtime_setting("SPEECH_BACKEND", "browser").strip().lower()
    if speech_backend != "python_local":
        return jsonify({"ok": False, "error": "Speech backend is not python_local"}), 400

    media_file = request.files.get("media_file")
    if not media_file:
        return jsonify({"ok": False, "error": "media_file is required"}), 400

    model_size = _runtime_setting("SPEECH_MODEL_SIZE", "base")
    ok, result = transcribe_media_bytes(media_file.read(), model_size=model_size)
    if not ok:
        return jsonify({"ok": False, "error": result}), 200
    return jsonify({"ok": True, "transcript": result}), 200


@assessment_bp.route("/<int:assessment_id>/prepare")
@login_required
def prepare_assessment(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    return render_template("assessment/prepare.html", assessment=assessment, now=now_ist_naive())


@assessment_bp.route("/<int:assessment_id>/start", methods=["GET", "POST"])
@login_required
def start_assessment(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    current_dt = now_ist_naive()
    is_visible = assessment.is_active and assessment.start_datetime <= current_dt

    if request.method == "POST":
        if not is_visible:
            flash("Assessment is not live yet.", "warning")
            return redirect(url_for("assessment.prepare_assessment", assessment_id=assessment.id))

        attempt = AssessmentAttempt(
            user_id=current_user.id,
            assessment_id=assessment.id,
            status="submitted",
            completed_at=now_ist_naive(),
            transcript=request.form.get("full_transcript", "").strip(),
            generated_report="Pending LLM evaluation.",
            video_path="question-wise-video-saved",
        )
        db.session.add(attempt)
        db.session.flush()

        evaluation_inputs = []
        for link in assessment.question_links:
            answer_key = f"answer_{link.question_id}"
            transcript_key = f"transcript_{link.question_id}"
            video_key = f"video_path_{link.question_id}"
            answer_text = request.form.get(answer_key, "").strip()
            transcript_text = request.form.get(transcript_key, "").strip()
            raw_video_path = request.form.get(video_key, "").strip()
            video_path = (
                raw_video_path
                if raw_video_path.startswith("uploads/question_videos/")
                else None
            )

            response = QuestionResponse(
                attempt_id=attempt.id,
                question_id=link.question_id,
                answer_text=answer_text,
                transcript_text=transcript_text,
                video_path=video_path,
            )
            db.session.add(response)
            evaluation_inputs.append(
                {
                    "question_id": link.question_id,
                    "question_name": link.question.question_name,
                    "question_text": link.question.question_text,
                    "answer_text": answer_text,
                    "transcript_text": transcript_text,
                }
            )

        report_data = evaluate_attempt(assessment.title, evaluation_inputs)
        _apply_report_to_attempt(attempt, report_data, list(attempt.responses))

        db.session.commit()
        flash("Assessment submitted.", "success")
        return redirect(url_for("assessment.preview_attempt", attempt_id=attempt.id))

    ordered_links = sorted(assessment.question_links, key=lambda x: x.question_order)
    total_question_seconds = sum(link.question.time_limit_seconds for link in ordered_links)
    speech_backend = _runtime_setting("SPEECH_BACKEND", "browser").strip().lower()

    return render_template(
        "assessment/take.html",
        assessment=assessment,
        is_visible=is_visible,
        now=current_dt,
        question_links=ordered_links,
        total_question_seconds=total_question_seconds,
        upload_url=url_for("assessment.upload_question_video", assessment_id=assessment.id),
        transcribe_url=url_for("assessment.transcribe_question", assessment_id=assessment.id),
        speech_backend=speech_backend,
    )


@assessment_bp.route("/attempt/<int:attempt_id>/preview")
@login_required
def preview_attempt(attempt_id):
    attempt = AssessmentAttempt.query.get_or_404(attempt_id)
    if attempt.user_id != current_user.id and not current_user.is_admin:
        flash("You do not have access to this attempt.", "danger")
        return redirect(url_for("dashboard.index"))

    ordered_responses = _ordered_attempt_responses(attempt)
    chart_rows = []
    for idx, response in enumerate(ordered_responses, start=1):
        chart_rows.append(
            {
                "label": f"Q{idx}",
                "score": float(response.score_pct or 0),
                "confidence": float(response.confidence_pct or 0),
                "accuracy": float(response.accuracy_pct or 0),
            }
        )

    return render_template(
        "assessment/preview.html",
        attempt=attempt,
        chart_rows=chart_rows,
        ordered_responses=ordered_responses,
    )


@assessment_bp.route("/attempt/<int:attempt_id>/regenerate-report", methods=["POST"])
@login_required
@admin_required
def regenerate_report(attempt_id):
    attempt = AssessmentAttempt.query.get_or_404(attempt_id)
    eval_inputs, ordered_responses = _build_eval_inputs_from_attempt(attempt)
    if not eval_inputs:
        flash("No response data found to regenerate report.", "warning")
        return redirect(url_for("assessment.preview_attempt", attempt_id=attempt.id))

    report_data = evaluate_attempt(attempt.assessment.title, eval_inputs)
    _apply_report_to_attempt(attempt, report_data, ordered_responses)
    db.session.commit()
    flash("Report regenerated successfully.", "success")
    return redirect(url_for("assessment.preview_attempt", attempt_id=attempt.id))


@assessment_bp.route("/my-records")
@login_required
def my_records():
    page = request.args.get("page", 1, type=int)
    attempt_query = AssessmentAttempt.query.filter_by(user_id=current_user.id).order_by(
        AssessmentAttempt.created_at.desc()
    )
    attempts, pagination = _paginate_query(attempt_query, page, per_page=10)
    all_attempts_q = AssessmentAttempt.query.filter_by(user_id=current_user.id)
    total_attempts = all_attempts_q.count()
    completed_attempts = all_attempts_q.filter_by(status="submitted").count()
    avg_score = all_attempts_q.with_entities(db.func.avg(AssessmentAttempt.score)).scalar() or 0
    stats = {
        "total_attempts": total_attempts,
        "completed_attempts": completed_attempts,
        "avg_score": round(float(avg_score), 2),
    }
    return render_template(
        "assessment/my_records.html",
        attempts=attempts,
        pagination=pagination,
        stats=stats,
    )
