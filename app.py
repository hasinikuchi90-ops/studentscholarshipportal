from __future__ import annotations

import os
from datetime import datetime, date

from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"


# -----------------------------
# Models
# -----------------------------
class User(db.Model, UserMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # "admin" or "student"
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    applications = db.relationship("Application", back_populates="student", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


class Scholarship(db.Model):
    __tablename__ = "scholarships"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    provider = db.Column(db.String(180), nullable=False)
    amount = db.Column(db.Integer, nullable=False, default=0)  # INR or any currency; keep simple as integer
    deadline = db.Column(db.Date, nullable=False)
    eligibility = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    link = db.Column(db.String(500), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    applications = db.relationship("Application", back_populates="scholarship", cascade="all, delete-orphan")


class Application(db.Model):
    __tablename__ = "applications"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    scholarship_id = db.Column(db.Integer, db.ForeignKey("scholarships.id"), nullable=False, index=True)

    status = db.Column(db.String(40), nullable=False, default="Submitted")  # Submitted / Under Review / Approved / Rejected
    notes = db.Column(db.Text, nullable=False, default="")
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship("User", back_populates="applications")
    scholarship = db.relationship("Scholarship", back_populates="applications")

    __table_args__ = (
        db.UniqueConstraint("student_id", "scholarship_id", name="uq_student_scholarship"),
    )


# -----------------------------
# Login
# -----------------------------
@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def admin_required():
    if not current_user.is_authenticated or not current_user.is_admin:
        abort(403)


# -----------------------------
# CLI-ish init (auto on first run)
# -----------------------------
def ensure_db_seeded():
    db.create_all()

    # seed admin if missing
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@college.edu")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")

    if not User.query.filter_by(email=admin_email).first():
        admin = User(full_name="Admin", email=admin_email, role="admin")
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()

    # seed a few scholarships if none exist
    if Scholarship.query.count() == 0:
        today = date.today()
        samples = [
            Scholarship(
                title="Merit Excellence Scholarship",
                provider="University Fund",
                amount=50000,
                deadline=today.replace(month=min(today.month + 1, 12), day=min(today.day, 28)),
                eligibility="CGPA 8.0+; Undergraduate students; Any branch",
                description="Supports high-performing students with strong academic records.",
                link="https://example.com/merit"
            ),
            Scholarship(
                title="Need-Based Financial Aid",
                provider="Student Welfare Office",
                amount=75000,
                deadline=today.replace(month=min(today.month + 2, 12), day=min(today.day, 28)),
                eligibility="Family income below threshold; Document verification required",
                description="Financial assistance for students requiring support to continue education.",
                link="https://example.com/needbased"
            ),
            Scholarship(
                title="Women in STEM Grant",
                provider="STEM Council",
                amount=60000,
                deadline=today.replace(month=min(today.month + 3, 12), day=min(today.day, 28)),
                eligibility="Women students in STEM; Essay submission required",
                description="Encourages and supports women pursuing STEM education.",
                link="https://example.com/wistem"
            ),
        ]
        db.session.add_all(samples)
        db.session.commit()


# -----------------------------
# Routes - Public
# -----------------------------
@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    upcoming_only = request.args.get("upcoming") == "1"

    scholarships_query = Scholarship.query
    if q:
        like = f"%{q}%"
        scholarships_query = scholarships_query.filter(
            (Scholarship.title.ilike(like)) |
            (Scholarship.provider.ilike(like)) |
            (Scholarship.eligibility.ilike(like))
        )
    if upcoming_only:
        scholarships_query = scholarships_query.filter(Scholarship.deadline >= date.today())

    scholarships = scholarships_query.order_by(Scholarship.deadline.asc()).all()
    return render_template("index.html", scholarships=scholarships, q=q, upcoming_only=upcoming_only)


@app.route("/scholarship/<int:scholarship_id>")
def scholarship_detail(scholarship_id: int):
    s = Scholarship.query.get_or_404(scholarship_id)
    return render_template("scholarship_detail.html", s=s)


# -----------------------------
# Auth
# -----------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not full_name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered. Please login.", "warning")
            return redirect(url_for("login"))

        u = User(full_name=full_name, email=email, role="student")
        u.set_password(password)
        db.session.add(u)
        db.session.commit()

        flash("Registration successful. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        u = User.query.filter_by(email=email).first()
        if not u or not u.check_password(password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        login_user(u)
        flash("Logged in successfully.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("index"))


# -----------------------------
# Student dashboard
# -----------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for("admin_dashboard"))

    # student
    apps = (
        Application.query
        .filter_by(student_id=current_user.id)
        .join(Scholarship)
        .order_by(Scholarship.deadline.asc())
        .all()
    )
    return render_template("student_dashboard.html", apps=apps)


@app.route("/apply/<int:scholarship_id>", methods=["POST"])
@login_required
def apply(scholarship_id: int):
    if current_user.is_admin:
        abort(403)

    s = Scholarship.query.get_or_404(scholarship_id)
    try:
        app_obj = Application(student_id=current_user.id, scholarship_id=s.id)
        db.session.add(app_obj)
        db.session.commit()
        flash("Application submitted!", "success")
    except Exception:
        db.session.rollback()
        flash("You have already applied for this scholarship.", "warning")

    return redirect(url_for("dashboard"))


# -----------------------------
# Admin dashboard
# -----------------------------
@app.route("/admin")
@login_required
def admin_dashboard():
    admin_required()
    scholarships = Scholarship.query.order_by(Scholarship.deadline.asc()).all()
    apps = (
        Application.query
        .join(Scholarship)
        .join(User)
        .order_by(Application.updated_at.desc())
        .limit(50)
        .all()
    )
    return render_template("admin_dashboard.html", scholarships=scholarships, apps=apps)


@app.route("/admin/scholarship/new", methods=["GET", "POST"])
@login_required
def admin_new_scholarship():
    admin_required()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        provider = request.form.get("provider", "").strip()
        amount = int(request.form.get("amount", "0") or "0")
        deadline_str = request.form.get("deadline", "").strip()
        eligibility = request.form.get("eligibility", "").strip()
        description = request.form.get("description", "").strip()
        link = request.form.get("link", "").strip() or None

        if not title or not provider or not deadline_str:
            flash("Title, Provider and Deadline are required.", "danger")
            return redirect(url_for("admin_new_scholarship"))

        try:
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Deadline must be in YYYY-MM-DD format.", "danger")
            return redirect(url_for("admin_new_scholarship"))

        s = Scholarship(
            title=title,
            provider=provider,
            amount=amount,
            deadline=deadline,
            eligibility=eligibility,
            description=description,
            link=link,
        )
        db.session.add(s)
        db.session.commit()
        flash("Scholarship created.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_scholarship_form.html", mode="new", s=None)


@app.route("/admin/scholarship/<int:scholarship_id>/edit", methods=["GET", "POST"])
@login_required
def admin_edit_scholarship(scholarship_id: int):
    admin_required()
    s = Scholarship.query.get_or_404(scholarship_id)

    if request.method == "POST":
        s.title = request.form.get("title", "").strip()
        s.provider = request.form.get("provider", "").strip()
        s.amount = int(request.form.get("amount", "0") or "0")
        deadline_str = request.form.get("deadline", "").strip()
        s.eligibility = request.form.get("eligibility", "").strip()
        s.description = request.form.get("description", "").strip()
        s.link = request.form.get("link", "").strip() or None

        try:
            s.deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Deadline must be in YYYY-MM-DD format.", "danger")
            return redirect(url_for("admin_edit_scholarship", scholarship_id=s.id))

        db.session.commit()
        flash("Scholarship updated.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_scholarship_form.html", mode="edit", s=s)


@app.route("/admin/scholarship/<int:scholarship_id>/delete", methods=["POST"])
@login_required
def admin_delete_scholarship(scholarship_id: int):
    admin_required()
    s = Scholarship.query.get_or_404(scholarship_id)
    db.session.delete(s)
    db.session.commit()
    flash("Scholarship deleted.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/application/<int:app_id>/update", methods=["POST"])
@login_required
def admin_update_application(app_id: int):
    admin_required()
    a = Application.query.get_or_404(app_id)
    status = request.form.get("status", "").strip()
    notes = request.form.get("notes", "").strip()

    allowed = {"Submitted", "Under Review", "Approved", "Rejected"}
    if status not in allowed:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin_dashboard"))

    a.status = status
    a.notes = notes
    db.session.commit()
    flash("Application updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.errorhandler(403)
def forbidden(_):
    return render_template("errors/403.html"), 403


@app.errorhandler(404)
def not_found(_):
    return render_template("errors/404.html"), 404


if __name__ == "__main__":
    with app.app_context():
        ensure_db_seeded()
    app.run(debug=True)
