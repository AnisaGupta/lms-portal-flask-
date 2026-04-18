# LMS Portal Prototype (Flask + SQLite)

## What you get
- Student login page (modern UI)
- Seeded demo database (SQLite)
- Dashboard with courses, announcements, upcoming due dates, assignments, and quick actions
- Assignment submission (prototype) to mark an item as "Submitted"

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000`

## Demo login
- **Student ID**: `23CS001`
- **Password**: `Student@123`

## Notes
- The database file is created automatically at `instance/lms.db` on first run.
