# FSAD-PS31 — Scholarship & Financial Aid Tracking Platform (Flask)

A simple web application to help students **find, apply for, and track scholarships/financial aid**.
Admins can **manage scholarship listings** and **update application statuses**.

## Features
### Student (User)
- Register/Login
- Browse & search scholarships
- Apply for scholarships
- Track application status (Submitted / Under Review / Approved / Rejected)

### Admin
- Login as admin
- Create/Edit/Delete scholarship listings
- View recent applications
- Update application status and add notes

## Tech Stack
- Python + Flask
- SQLite (local DB)
- Flask-Login (auth)
- Bootstrap (UI)

## Quick Start (Windows / Mac / Linux)
1. **Open terminal** inside this folder
2. Create venv and install:
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Mac/Linux
   source venv/bin/activate

   pip install -r requirements.txt
   ```
3. Run:
   ```bash
   python app.py
   ```
4. Open in browser:
   - http://127.0.0.1:5000

## Demo Admin Account
- Email: `admin@college.edu`
- Password: `admin123`

> You can change admin credentials using environment variables:
```bash
# Windows (PowerShell)
$env:ADMIN_EMAIL="admin@yourcollege.edu"
$env:ADMIN_PASSWORD="StrongPass123"
python app.py

# Mac/Linux
export ADMIN_EMAIL="admin@yourcollege.edu"
export ADMIN_PASSWORD="StrongPass123"
python app.py
```

## Notes
- The database file is `app.db` (auto-created on first run).
- This is a clean starter project you can extend with:
  - document uploads for applications
  - email notifications for deadlines
  - pagination, filtering by category
  - role-based admin UI enhancements
"# studentscholarshipportal" 
"# studentscholarshipportal" 
"# studentscholarshipportal" 
"# studentscholarshipportal" 
