from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager
from app.timeutils import now_ist_naive


class TimeStampedModel:
    created_at = db.Column(db.DateTime, default=now_ist_naive, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=now_ist_naive, onupdate=now_ist_naive, nullable=False
    )


class User(UserMixin, TimeStampedModel, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    mobile = db.Column(db.String(20), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user", nullable=False)
    is_active_user = db.Column(db.Boolean, default=True, nullable=False)

    attempts = db.relationship("AssessmentAttempt", back_populates="user", lazy="dynamic")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


class Category(TimeStampedModel, db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    questions = db.relationship("Question", back_populates="category", lazy="dynamic")


class Question(TimeStampedModel, db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    question_name = db.Column(db.String(160), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    time_limit_seconds = db.Column(db.Integer, default=120, nullable=False)
    level = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    category = db.relationship("Category", back_populates="questions")

    assessment_links = db.relationship(
        "AssessmentQuestion", back_populates="question", cascade="all, delete-orphan"
    )


class Assessment(TimeStampedModel, db.Model):
    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True)
    assessment_number = db.Column(db.String(50), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    start_datetime = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)

    question_links = db.relationship(
        "AssessmentQuestion", back_populates="assessment", cascade="all, delete-orphan"
    )
    attempts = db.relationship("AssessmentAttempt", back_populates="assessment")
    category = db.relationship("Category")


class AssessmentQuestion(db.Model):
    __tablename__ = "assessment_questions"

    assessment_id = db.Column(
        db.Integer, db.ForeignKey("assessments.id"), primary_key=True, nullable=False
    )
    question_id = db.Column(
        db.Integer, db.ForeignKey("questions.id"), primary_key=True, nullable=False
    )
    question_order = db.Column(db.Integer, default=1, nullable=False)

    assessment = db.relationship("Assessment", back_populates="question_links")
    question = db.relationship("Question", back_populates="assessment_links")


class AssessmentAttempt(TimeStampedModel, db.Model):
    __tablename__ = "assessment_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id"), nullable=False)
    started_at = db.Column(db.DateTime, default=now_ist_naive, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(30), default="in_progress", nullable=False)
    score = db.Column(db.Float, nullable=True)
    overall_confidence = db.Column(db.Float, nullable=True)
    overall_accuracy = db.Column(db.Float, nullable=True)
    generated_report = db.Column(db.Text, nullable=True)
    report_json = db.Column(db.Text, nullable=True)
    transcript = db.Column(db.Text, nullable=True)
    video_path = db.Column(db.String(255), nullable=True)

    user = db.relationship("User", back_populates="attempts")
    assessment = db.relationship("Assessment", back_populates="attempts")
    responses = db.relationship(
        "QuestionResponse", back_populates="attempt", cascade="all, delete-orphan"
    )


class QuestionResponse(TimeStampedModel, db.Model):
    __tablename__ = "question_responses"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("assessment_attempts.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    answer_text = db.Column(db.Text, nullable=True)
    transcript_text = db.Column(db.Text, nullable=True)
    video_path = db.Column(db.String(255), nullable=True)
    score_pct = db.Column(db.Float, nullable=True)
    confidence_pct = db.Column(db.Float, nullable=True)
    accuracy_pct = db.Column(db.Float, nullable=True)
    ai_summary = db.Column(db.Text, nullable=True)
    ai_improvements = db.Column(db.Text, nullable=True)

    attempt = db.relationship("AssessmentAttempt", back_populates="responses")
    question = db.relationship("Question")


class AppSetting(TimeStampedModel, db.Model):
    __tablename__ = "app_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(120), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)


@login_manager.user_loader
def load_user(user_id: str):
    return User.query.get(int(user_id))
