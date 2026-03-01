from flask import Blueprint, render_template
from flask_login import current_user, login_required
from sqlalchemy import func
from datetime import timedelta

from app.models import Assessment, AssessmentAttempt, Category, Question, User
from app.timeutils import now_ist_naive


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    now = now_ist_naive()
    upcoming_assessments = Assessment.query.filter(
        Assessment.start_datetime > now, Assessment.is_active.is_(True)
    ).order_by(Assessment.start_datetime.asc()).all()
    active_assessments = Assessment.query.filter(
        Assessment.start_datetime <= now, Assessment.is_active.is_(True)
    ).order_by(Assessment.start_datetime.asc()).all()
    attempt_query = AssessmentAttempt.query
    if not current_user.is_admin:
        attempt_query = attempt_query.filter_by(user_id=current_user.id)
    recent_attempts = attempt_query.order_by(AssessmentAttempt.created_at.desc()).limit(10).all()

    dashboard_stats = {}
    admin_summary = {}
    if current_user.is_admin:
        total_attempts = AssessmentAttempt.query.count()
        submitted_attempts = AssessmentAttempt.query.filter_by(status="submitted").count()
        avg_score = AssessmentAttempt.query.with_entities(func.avg(AssessmentAttempt.score)).scalar() or 0
        completion_rate = round((submitted_attempts / total_attempts) * 100, 2) if total_attempts else 0
        recent_users = User.query.filter_by(role="user").order_by(User.created_at.desc()).limit(8).all()
        recent_assessments = Assessment.query.order_by(Assessment.created_at.desc()).limit(8).all()
        last_7_days = now - timedelta(days=6)
        trend_attempts = (
            AssessmentAttempt.query.filter(AssessmentAttempt.created_at >= last_7_days)
            .order_by(AssessmentAttempt.created_at.asc())
            .all()
        )
        daily_counts = {}
        for i in range(7):
            day = (last_7_days + timedelta(days=i)).strftime("%d %b")
            daily_counts[day] = 0
        for item in trend_attempts:
            key = item.created_at.strftime("%d %b")
            if key in daily_counts:
                daily_counts[key] += 1

        dashboard_stats = {
            "total_users": User.query.filter_by(role="user").count(),
            "total_assessments": Assessment.query.count(),
            "total_categories": Category.query.count(),
            "total_questions": Question.query.count(),
            "total_attempts": total_attempts,
            "submitted_attempts": submitted_attempts,
            "average_score": round(float(avg_score), 2),
            "completion_rate": completion_rate,
        }
        admin_summary = {
            "recent_users": recent_users,
            "recent_assessments": recent_assessments,
            "trend_labels": list(daily_counts.keys()),
            "trend_values": list(daily_counts.values()),
        }
    else:
        user_attempt_q = AssessmentAttempt.query.filter_by(user_id=current_user.id)
        total_assessments = Assessment.query.filter(Assessment.is_active.is_(True)).count()
        attended_unique = user_attempt_q.with_entities(AssessmentAttempt.assessment_id).distinct().count()
        avg_score = user_attempt_q.with_entities(func.avg(AssessmentAttempt.score)).scalar() or 0

        dashboard_stats = {
            "total_assessments": total_assessments,
            "attended_assessments": attended_unique,
            "pending_assessments": max(total_assessments - attended_unique, 0),
            "total_attempts": user_attempt_q.count(),
            "submitted_attempts": user_attempt_q.filter_by(status="submitted").count(),
            "average_score": round(float(avg_score), 2),
        }

    return render_template(
        "dashboard/index.html",
        upcoming_assessments=upcoming_assessments,
        active_assessments=active_assessments,
        recent_attempts=recent_attempts,
        now=now,
        is_admin=current_user.is_admin,
        dashboard_stats=dashboard_stats,
        admin_summary=admin_summary,
    )
