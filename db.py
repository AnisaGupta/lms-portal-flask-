import os
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash


def _ensure_instance_dir(app):
    os.makedirs(app.instance_path, exist_ok=True)


def get_db(app):
    _ensure_instance_dir(app)
    db_path = os.path.join(app.instance_path, "lms.db")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


# ---------------- DATABASE SCHEMA ----------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id TEXT UNIQUE NOT NULL,
  full_name TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  avatar_color TEXT NOT NULL DEFAULT '#6d5efc',
  created_at TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'student'
);

CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL,
  title TEXT NOT NULL,
  instructor TEXT NOT NULL,
  term TEXT NOT NULL,
  accent TEXT NOT NULL DEFAULT '#6d5efc'
);

CREATE TABLE IF NOT EXISTS enrollments (
  user_id INTEGER NOT NULL,
  course_id INTEGER NOT NULL,
  PRIMARY KEY (user_id, course_id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS announcements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  posted_at TEXT NOT NULL,
  FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  due_at TEXT NOT NULL,
  points INTEGER NOT NULL DEFAULT 100,
  status TEXT NOT NULL DEFAULT 'Open',
  FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assignment_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  submitted_at TEXT NOT NULL,
  note TEXT,
  UNIQUE (assignment_id, user_id),
  FOREIGN KEY (assignment_id) REFERENCES assignments(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
"""


def init_db(app):
    conn = get_db(app)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def seed_db(app):
    conn = get_db(app)
    try:

        existing = conn.execute(
            "SELECT id FROM users WHERE student_id=?",
            ("23CS001",)
        ).fetchone()

        if existing:
            conn.close()
            return

        now = datetime.now()

        # ---------------- USERS ----------------
        student_id = conn.execute(
            """
            INSERT INTO users (student_id, full_name, email, password_hash, avatar_color, created_at, role)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "23CS001",
                "Anisa Gupta",
                "23cs001@college.edu",
                generate_password_hash("Student@123"),
                "#6d5efc",
                now.isoformat(timespec="seconds"),
                "student",
            ),
        ).lastrowid

        conn.execute(
            """
            INSERT INTO users (student_id, full_name, email, password_hash, avatar_color, created_at, role)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "TCH001",
                "Demo Teacher",
                "teacher@college.edu",
                generate_password_hash("Teacher@123"),
                "#22c55e",
                now.isoformat(timespec="seconds"),
                "teacher",
            ),
        )

        # ---------------- COURSES ----------------
        courses = [
            ("CS301", "Software Engineering", "Dr. A. Mehta", "Spring 2026", "#6d5efc"),
            ("CS305", "Database Systems", "Prof. R. Sharma", "Spring 2026", "#22c55e"),
            ("CS312", "Web Technologies", "Ms. P. Nair", "Spring 2026", "#f97316"),
            ("CS320", "Data Structures & Algorithms", "Dr. K. Singh", "Spring 2026", "#e11d48"),
            ("CS330", "Operating Systems", "Prof. V. Rao", "Spring 2026", "#0ea5e9"),
        ]

        course_ids = []
        for c in courses:
            cid = conn.execute(
                "INSERT INTO courses (code, title, instructor, term, accent) VALUES (?, ?, ?, ?, ?)",
                c,
            ).lastrowid
            course_ids.append(cid)

        # 🔥🔥🔥 MOST IMPORTANT FIX (ENROLLMENT)
        for cid in course_ids:
            conn.execute(
                "INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)",
                (student_id, cid),
            )

        # ---------------- ANNOUNCEMENTS ----------------
        conn.execute(
            """
            INSERT INTO announcements (course_id, title, body, posted_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                course_ids[0],
                "Welcome!",
                "Classes have started. Check assignments regularly.",
                now.isoformat(timespec="minutes"),
            ),
        )

        # ---------------- ASSIGNMENTS ----------------
        conn.execute(
            """
            INSERT INTO assignments (course_id, title, description, due_at, points, status)
            VALUES (?, ?, ?, ?, ?, 'Open')
            """,
            (
                course_ids[0],
                "First Assignment",
                "Complete basics of LMS",
                (now + timedelta(days=2)).isoformat(timespec="minutes"),
                100,
            ),
        )
        # ---------- EXTRA ANNOUNCEMENTS ----------
        extra_announcements = [
                ("SQL Lab Update", "Practice joins and queries."),
                ("UI Review", "Bring your UI for feedback."),
                ("Project Deadline", "Submit your mini project this week."),
                ("Weekly Update", "Check dashboard regularly."),
                ("Reminder", "Complete pending assignments."),
        ]

        for i, (title, body) in enumerate(extra_announcements):
            conn.execute("""
                INSERT INTO announcements (course_id, title, body, posted_at)
                VALUES (?, ?, ?, ?)
             """, (
                    course_ids[i % len(course_ids)],   # rotates courses
                    title,
                    body,
                    now.isoformat(timespec="minutes")
                ))

# ---------- EXTRA ASSIGNMENTS ----------
        extra_assignments = [
                ("SRS Document", "Prepare SRS document", 2),
                ("Use Case Diagram", "Design diagram", 4),
                ("SQL Queries", "Solve given queries", 1),
                ("Normalization", "Normalize database", 3),
                ("Login Page UI", "Build login page", 2),
                ("Dashboard UI", "Design dashboard", 5),
                ("Presentation Outline", "Submit outline", 6),
        ]

        for i, (title, desc, days) in enumerate(extra_assignments):
            conn.execute("""
                INSERT INTO assignments (course_id, title, description, due_at, points, status)
                VALUES (?, ?, ?, ?, ?, 'Open')
            """, (
                course_ids[i % len(course_ids)],
                title,
                desc,
                (now + timedelta(days=days)).isoformat(timespec="minutes"),
                100
            ))
        conn.commit()

    finally:
        conn.close()