import os
from datetime import datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import get_db, init_db, seed_db


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me"),
    )

    with app.app_context():
        init_db(app)
        seed_db(app)

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def current_user():
        uid = session.get("user_id")
        if not uid:
            return None
        conn = get_db(app)
        try:
            return conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        finally:
            conn.close()

    def teacher_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("teacher_login"))
            user = current_user()
            if not user or user["role"] != "teacher":
                flash("You must be a teacher to access that page.", "error")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    @app.context_processor
    def inject_globals():
        return {"me": current_user(), "now": datetime.now()}

    @app.get("/")
    def index():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            student_id = (request.form.get("student_id") or "").strip()
            password = request.form.get("password") or ""

            conn = get_db(app)
            try:
                user = conn.execute(
                    "SELECT * FROM users WHERE student_id=?", (student_id,)
                ).fetchone()
            finally:
                conn.close()

            if not user or not check_password_hash(user["password_hash"], password):
                flash("Invalid Student ID or password.", "error")
                return render_template("login.html", student_id=student_id), 401

            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['full_name'].split()[0]}!", "success")
            return redirect(url_for("dashboard"))

        return render_template("login.html", student_id="")

    @app.post("/logout")
    def logout():
        session.clear()
        flash("Logged out successfully.", "success")
        return redirect(url_for("login"))

    @app.route("/teacher/login", methods=["GET", "POST"])
    def teacher_login():
        # If already logged in as teacher, go straight to teacher dashboard.
        if session.get("user_id"):
            user = current_user()
            if user and user["role"] == "teacher":
                return redirect(url_for("teacher_dashboard"))

        if request.method == "POST":
            # Some browsers autofill using "student_id"; accept both to avoid confusion.
            teacher_id = (
                request.form.get("teacher_id")
                or request.form.get("student_id")
                or ""
            ).strip()
            password = (request.form.get("password") or "").strip()

            conn = get_db(app)
            try:
                user = conn.execute(
                    "SELECT * FROM users WHERE student_id=? AND role='teacher'",
                    (teacher_id,),
                ).fetchone()
            finally:
                conn.close()

            if not user or not check_password_hash(user["password_hash"], password):
                flash("Invalid Teacher ID or password.", "error")
                return render_template(
                    "teacher_login.html", teacher_id=teacher_id
                ), 401

            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['full_name'].split()[0]}!", "success")
            return redirect(url_for("teacher_dashboard"))

        return render_template("teacher_login.html", teacher_id="")

    @app.get("/dashboard")
    @login_required
    def dashboard():
        conn = get_db(app)
        try:
            courses = conn.execute(
                """
                SELECT c.*
                FROM courses c
                JOIN enrollments e ON e.course_id = c.id
                WHERE e.user_id = ?
                ORDER BY c.code
                """,
                (session["user_id"],),
            ).fetchall()

            announcements = conn.execute(
                """
                SELECT a.*, c.code, c.accent
                FROM announcements a
                JOIN courses c ON c.id = a.course_id
                JOIN enrollments e ON e.course_id = c.id
                WHERE e.user_id = ?
                ORDER BY a.posted_at DESC
                LIMIT 5
                """,
                (session["user_id"],),
            ).fetchall()

            upcoming = conn.execute(
                """
                SELECT asg.*, c.code, c.title AS course_title, c.accent,
                       s.submitted_at AS submitted_at
                FROM assignments asg
                JOIN courses c ON c.id = asg.course_id
                JOIN enrollments e ON e.course_id = c.id
                LEFT JOIN submissions s
                  ON s.assignment_id = asg.id AND s.user_id = e.user_id
                WHERE e.user_id = ?
                ORDER BY datetime(asg.due_at) ASC
                LIMIT 8
                """,
                (session["user_id"],),
            ).fetchall()

        finally:
            conn.close()

        stats = {
            "courses": len(courses),
            "due_soon": sum(1 for a in upcoming if not a["submitted_at"]),
            "submitted": sum(1 for a in upcoming if a["submitted_at"]),
        }
        return render_template(
            "dashboard.html",
            courses=courses,
            announcements=announcements,
            upcoming=upcoming,
            stats=stats,
        )

    @app.get("/teacher/dashboard")
    @teacher_required
    def teacher_dashboard():
        conn = get_db(app)
        try:
            courses = conn.execute(
                """
                SELECT c.*,
                       COUNT(DISTINCT asg.id) AS assignment_count,
                       COUNT(DISTINCT sub.id) AS submission_count
                FROM courses c
                LEFT JOIN assignments asg ON asg.course_id = c.id
                LEFT JOIN submissions sub ON sub.assignment_id = asg.id
                GROUP BY c.id
                ORDER BY c.code
                """
            ).fetchall()
        finally:
            conn.close()

        totals = {
            "courses": len(courses),
            "assignments": sum(c["assignment_count"] for c in courses),
            "submissions": sum(c["submission_count"] for c in courses),
        }

        return render_template(
            "teacher_dashboard.html", courses=courses, totals=totals
        )

    @app.route("/teacher/courses/<int:course_id>/assignments", methods=["GET", "POST"])
    @teacher_required
    def teacher_course_assignments(course_id: int):
        conn = get_db(app)
        try:
            course = conn.execute(
                "SELECT * FROM courses WHERE id=?", (course_id,)
            ).fetchone()
            if not course:
                flash("Course not found.", "error")
                return redirect(url_for("teacher_dashboard"))

            if request.method == "POST":
                title = (request.form.get("title") or "").strip()
                description = (request.form.get("description") or "").strip()
                due_at = (request.form.get("due_at") or "").strip()
                points_raw = (request.form.get("points") or "").strip()
                try:
                    points = int(points_raw or "0")
                except ValueError:
                    points = 0

                if not title or not due_at:
                    flash("Title and due date are required.", "error")
                else:
                    conn.execute(
                        """
                        INSERT INTO assignments (course_id, title, description, due_at, points, status)
                        VALUES (?, ?, ?, ?, ?, 'Open')
                        """,
                        (course_id, title, description, due_at, points or 0),
                    )
                    conn.commit()
                    flash("Assignment created.", "success")

            assignments = conn.execute(
                """
                SELECT asg.*
                FROM assignments asg
                WHERE asg.course_id = ?
                ORDER BY datetime(asg.due_at) ASC
                """,
                (course_id,),
            ).fetchall()
        finally:
            conn.close()

        return render_template(
            "teacher_course_assignments.html",
            course=course,
            assignments=assignments,
        )

    @app.post("/teacher/assignments/<int:assignment_id>/delete")
    @teacher_required
    def teacher_delete_assignment(assignment_id: int):
        conn = get_db(app)
        try:
            row = conn.execute(
                "SELECT id, course_id FROM assignments WHERE id=?", (assignment_id,)
            ).fetchone()
            if not row:
                flash("Assignment not found.", "error")
                return redirect(url_for("teacher_dashboard"))

            conn.execute("DELETE FROM assignments WHERE id=?", (assignment_id,))
            conn.commit()
            flash("Assignment deleted.", "success")
            course_id = row["course_id"]
        finally:
            conn.close()

        return redirect(
            url_for("teacher_course_assignments", course_id=course_id)
        )

    @app.route(
        "/teacher/courses/<int:course_id>/announcements", methods=["GET", "POST"]
    )
    @teacher_required
    def teacher_course_announcements(course_id: int):
        conn = get_db(app)
        try:
            course = conn.execute(
                "SELECT * FROM courses WHERE id=?", (course_id,)
            ).fetchone()
            if not course:
                flash("Course not found.", "error")
                return redirect(url_for("teacher_dashboard"))

            if request.method == "POST":
                title = (request.form.get("title") or "").strip()
                body = (request.form.get("body") or "").strip()
                if not title or not body:
                    flash("Title and body are required.", "error")
                else:
                    conn.execute(
                        """
                        INSERT INTO announcements (course_id, title, body, posted_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            course_id,
                            title,
                            body,
                            datetime.now().isoformat(timespec="minutes"),
                        ),
                    )
                    conn.commit()
                    flash("Announcement posted.", "success")

            announcements = conn.execute(
                """
                SELECT a.*
                FROM announcements a
                WHERE a.course_id = ?
                ORDER BY datetime(a.posted_at) DESC
                """,
                (course_id,),
            ).fetchall()
        finally:
            conn.close()

        return render_template(
            "teacher_course_announcements.html",
            course=course,
            announcements=announcements,
        )

    @app.post("/teacher/announcements/<int:announcement_id>/delete")
    @teacher_required
    def teacher_delete_announcement(announcement_id: int):
        conn = get_db(app)
        try:
            row = conn.execute(
                "SELECT id, course_id FROM announcements WHERE id=?",
                (announcement_id,),
            ).fetchone()
            if not row:
                flash("Announcement not found.", "error")
                return redirect(url_for("teacher_dashboard"))

            conn.execute("DELETE FROM announcements WHERE id=?", (announcement_id,))
            conn.commit()
            flash("Announcement deleted.", "success")
            course_id = row["course_id"]
        finally:
            conn.close()

        return redirect(
            url_for("teacher_course_announcements", course_id=course_id)
        )

    @app.get("/assignments")
    @login_required
    def assignments():
        conn = get_db(app)
        try:
            rows = conn.execute(
                """
                SELECT asg.*, c.code, c.title AS course_title, c.accent,
                       s.submitted_at AS submitted_at
                FROM assignments asg
                JOIN courses c ON c.id = asg.course_id
                JOIN enrollments e ON e.course_id = c.id
                LEFT JOIN submissions s
                  ON s.assignment_id = asg.id AND s.user_id = e.user_id
                WHERE e.user_id = ?
                ORDER BY datetime(asg.due_at) ASC
                """,
                (session["user_id"],),
            ).fetchall()
        finally:
            conn.close()

        return render_template("assignments.html", assignments=rows)

    @app.get("/classwork")
    @login_required
    def classwork():
        conn = get_db(app)
        try:
            courses = conn.execute(
                """
                SELECT c.*, COUNT(asg.id) AS assignment_count
                FROM courses c
                JOIN enrollments e ON e.course_id = c.id
                LEFT JOIN assignments asg ON asg.course_id = c.id
                WHERE e.user_id = ?
                GROUP BY c.id
                ORDER BY c.code
                """,
                (session["user_id"],),
            ).fetchall()
        finally:
            conn.close()
        return render_template("classwork.html", courses=courses)

    @app.get("/calendar")
    @login_required
    def calendar():
        conn = get_db(app)
        try:
            rows = conn.execute(
                """
                SELECT asg.id, asg.title, asg.due_at, c.code, c.accent,
                       s.submitted_at AS submitted_at
                FROM assignments asg
                JOIN courses c ON c.id = asg.course_id
                JOIN enrollments e ON e.course_id = c.id
                LEFT JOIN submissions s
                  ON s.assignment_id = asg.id AND s.user_id = e.user_id
                WHERE e.user_id = ?
                ORDER BY datetime(asg.due_at) ASC
                """,
                (session["user_id"],),
            ).fetchall()
        finally:
            conn.close()
        return render_template("calendar.html", items=rows)

    @app.get("/profile")
    @login_required
    def profile():
        return render_template("profile.html")

    @app.post("/submit/<int:assignment_id>")
    @login_required
    def submit_assignment(assignment_id: int):
        note = (request.form.get("note") or "").strip()
        conn = get_db(app)
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO submissions (assignment_id, user_id, submitted_at, note)
                VALUES (?, ?, ?, ?)
                """,
                (
                    assignment_id,
                    session["user_id"],
                    datetime.now().isoformat(timespec="seconds"),
                    note or None,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        flash("Submission recorded (prototype).", "success")
        ref = request.headers.get("Referer") or url_for("assignments")
        return redirect(ref)

    @app.errorhandler(404)
    def not_found(_):
        return render_template("404.html"), 404

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", "5001"))
    app.run(debug=True, port=port)

