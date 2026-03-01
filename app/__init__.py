import os
from datetime import timedelta

from flask import Flask
from flask.cli import with_appcontext
import click

from app.config import Config
from app.extensions import db, login_manager, migrate
from app.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    Category,
    Question,
    User,
)
from app.timeutils import now_ist_naive


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    from app.blueprints.auth import auth_bp
    from app.blueprints.admin import admin_bp
    from app.blueprints.assessment import assessment_bp
    from app.blueprints.dashboard import dashboard_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(assessment_bp)
    app.register_blueprint(dashboard_bp)

    register_cli_commands(app)

    return app


def register_cli_commands(app):
    @app.cli.command("seed-demo")
    @with_appcontext
    def seed_demo_data():
        if User.query.filter_by(email="admin@interviewapp.com").first() is None:
            admin_user = User(
                full_name="System Admin",
                email="admin@interviewapp.com",
                mobile="8888888888",
                role="admin",
            )
            admin_user.set_password("Admin@123")
            db.session.add(admin_user)

        if User.query.filter_by(email="demo@interviewapp.com").first() is None:
            user = User(
                full_name="Demo Candidate",
                email="demo@interviewapp.com",
                mobile="9999999999",
                role="user",
            )
            user.set_password("Password@123")
            db.session.add(user)

        cat_python = Category.query.filter_by(name="Python").first()
        if cat_python is None:
            cat_python = Category(name="Python")
            db.session.add(cat_python)

        cat_hr = Category.query.filter_by(name="HR").first()
        if cat_hr is None:
            cat_hr = Category(name="HR")
            db.session.add(cat_hr)

        db.session.flush()

        if Question.query.count() == 0:
            q1 = Question(
                question_name="Python OOP",
                question_text="Explain the difference between @staticmethod and @classmethod.",
                time_limit_seconds=180,
                level="Intermediate",
                category_id=cat_python.id,
            )
            q2 = Question(
                question_name="Conflict Handling",
                question_text="Tell us about a time you resolved a team conflict.",
                time_limit_seconds=240,
                level="Basic",
                category_id=cat_hr.id,
            )
            db.session.add_all([q1, q2])
            db.session.flush()

        if Assessment.query.filter_by(assessment_number="ASMT-001").first() is None:
            assessment = Assessment(
                assessment_number="ASMT-001",
                title="Backend + HR Round",
                start_datetime=now_ist_naive() + timedelta(hours=1),
                duration_minutes=45,
                category_id=cat_python.id,
            )
            db.session.add(assessment)
            db.session.flush()

            for idx, question in enumerate(Question.query.order_by(Question.id).all(), start=1):
                db.session.add(
                    AssessmentQuestion(
                        assessment_id=assessment.id,
                        question_id=question.id,
                        question_order=idx,
                    )
                )

        db.session.commit()
        click.echo("Demo data seeded.")
