# College ERP, OBE & NBA Accreditation Management System

An integrated College ERP, Academic Management, Outcome-Based Education (OBE), NBA Accreditation, and VTU Scheme/Regulation platform.

Built with **Python, Django, HTML5, CSS, vanilla JavaScript, and SQLite** for lightweight local development, with planned **PostgreSQL** deployment on the college local area network (LAN). **No Docker and no Node.js required.**

---

## Key Features & Architecture
- **Zero-Daemon Local Development:** Uses SQLite locally; no Docker engine or background database server needed.
- **11-PO / 12-PO Coexistence:**
  - Schemes prior to 2025: Uses configured **12-PO framework** (PO1 through PO12).
  - Schemes 2025 onwards: Uses configured **11-PO framework** (PO1 through PO11).
  - Both frameworks coexist cleanly without data contamination or fake outcome metrics.
- **Role-Based Access Control:** Secure server-side authorization across 8 institutional roles:
  1. Super Administrator
  2. Principal / Management
  3. HOD / Department Coordinator
  4. Faculty
  5. Exam Cell
  6. IQAC / NBA Coordinator
  7. Student
  8. Auditor / Read-only Reviewer
- **Tamper-Evident Audit Trail:** Every login, logout, failed authentication, permission denial, and administrative action is logged to the database.

---

## Quick Start on Windows PowerShell

### 1. Prerequisites
- Python 3.10+ (Python 3.12 recommended)
- Git for Windows

### 2. Virtual Environment Setup
Open Windows PowerShell in the project directory:

```powershell
# Create Python virtual environment
py -m venv .venv
# Alternatively: python -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*Note: If PowerShell execution policy restricts script activation, invoke Python directly from `.venv`:*
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Run Database Migrations
```powershell
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
```

### 4. Seed Synthetic Development Accounts & Modules
```powershell
# Phase 1: Institutional Roles & Synthetic Admin Accounts
.\.venv\Scripts\python.exe manage.py setup_initial_data

# Phase 2: Departments, Programs, VTU Schemes (11-PO/12-PO) & Cohorts
.\.venv\Scripts\python.exe manage.py seed_institution_data

# Phase 3: Faculty Roster, Students & Course Catalogue
.\.venv\Scripts\python.exe manage.py seed_phase3_data

# Phase 4: Academic Calendar, Timetable, Bell Schedules, Attendance & Policies
.\.venv\Scripts\python.exe manage.py seed_phase4_data
```

This configuration seeds standard institutional groups and creates synthetic test accounts with password `CollegeAdmin@2026`:
- `admin` (Super Administrator)
- `principal` (Principal / Management)
- `hod_cse` (HOD Computer Science)
- `faculty_vr` (Faculty)
- `exam_cell` (Exam Cell)
- `iqac_coord` (IQAC / NBA Coordinator)
- `student_demo` (Student)
- `auditor` (External Academic Auditor)

### 5. Run System Verification Tests (All 49 Automated Tests Passing)
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

### 6. Start the Development Server
```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Open your browser at: **`http://127.0.0.1:8000/`**

---

## College LAN Deployment (Phase 10 Target)
For production college LAN deployment:
1. Configure `.env` with:
   ```env
   DEBUG=False
   ALLOWED_HOSTS=192.168.1.100,erp.college.lan
   DB_ENGINE=django.db.backends.postgresql
   DB_NAME=college_erp
   DB_USER=erp_admin
   DB_PASSWORD=SecurePasswordHere
   DB_HOST=localhost
   DB_PORT=5432
   ```
2. Serve via a production WSGI server (e.g. Waitress or Gunicorn with NGINX reverse proxy).
3. SQLite is reserved strictly for local development and unit tests.
