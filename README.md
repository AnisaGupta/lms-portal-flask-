# 🎓 LMS Portal (Flask + SQLite)

A modern **Learning Management System (LMS)** prototype built using **Flask** and **SQLite**, featuring student and teacher dashboards, assignment tracking, and course management.

---

## 🚀 Features

### 👨‍🎓 Student Side
- Secure login system
- View enrolled courses
- Track assignments and due dates
- Submit assignments (prototype)
- View announcements
- Dashboard with quick stats

### 👩‍🏫 Teacher Side
- Teacher login dashboard
- Create and manage assignments
- Post announcements
- View course-level activity

---

## 🛠️ Tech Stack

- **Backend**: Flask (Python)
- **Database**: SQLite
- **Frontend**: HTML, CSS (Custom UI)
- **Authentication**: Werkzeug password hashing

---

## ⚡ Quick Start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py

## 🔐 Demo Credentials
👨‍🎓 Student
ID: 23CS001
Password: Student@123
👩‍🏫 Teacher
ID: TCH001
Password: Teacher@123

## Notes
- The database file is created automatically at `instance/lms.db` on first run.
