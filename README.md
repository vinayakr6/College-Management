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
- **Collapsible Left-Sidebar & Admin Module Access Control:** Clean, grouped left-hand sidebar (`Overview`, `Academics`, `Exams & OBE`, `Quality & Campus`, `Administration`) that collapses on click with persistent preference, dynamically hiding unauthorized options and enforcing Admin-configured `Role x Module` matrix (`/access-control/`) and per-user module overrides server-side via `ModuleAccessMiddleware`.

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

# Phase 5: CIE Assessments, Tests, AAT, Grade Policies, Exam Sessions & SEE Results
.\.venv\Scripts\python.exe manage.py seed_phase5_data

# Phase 6: PEOs, PSOs, 11-PO/12-PO Frameworks, CO-PO Matrices, Attainment & NBA Evidence
.\.venv\Scripts\python.exe manage.py seed_phase6_data

# Phase 7: Historical CSV/XLSX Migration, 11/12-PO Preservation, Dry-Run & Provenance
.\.venv\Scripts\python.exe manage.py seed_phase7_data

# Phase 8: NBA Accreditation, 10 Criteria Readiness Matrix, SAR Criterion 3 Snapshots
.\.venv\Scripts\python.exe manage.py seed_phase8_data

# Phase 9 (Module 1): IQAC, Committees, Meetings, FDPs/Events & Annual Reports
.\.venv\Scripts\python.exe manage.py seed_iqac_data

# Phase 9 (Module 2): Research Publications, Grants/Consultancy, Patents & Projects
.\.venv\Scripts\python.exe manage.py seed_research_data

# Phase 9 (Module 3): Training, Internships & Placements
.\.venv\Scripts\python.exe manage.py seed_placements_data

# Phase 9 (Module 4): Library, Laboratories & Asset Inventory
.\.venv\Scripts\python.exe manage.py seed_library_data

# Phase 9 (Module 5): Targeted Notices, Service Requests & In-App Notifications
.\.venv\Scripts\python.exe manage.py seed_notifications_data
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

### 5. Run System Verification Tests (All 118 Automated Tests Passing)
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

## Phase 5: Continuous Internal Evaluation (CIE), Examinations & VTU Grading

Phase 5 delivers end-to-end evaluation management with rigorous regulatory compliance:
- **Versioned CIE Policies (`AssessmentSchemePolicy`):**
  - VTU standard 50 marks CIE (30 marks Tests + 20 marks AAT, min 20 to pass).
  - Configurable aggregation rules: `BEST_2_OF_3`, `ALL_TESTS_AVG`, and `WEIGHTED_SUM`.
  - Scheme-linked versioning coexisting across 11-PO (2025+) and 12-PO (pre-2025) regulations.
- **Faculty CIE Workspace & Batch Marks Entry:**
  - Component management (IA-1, IA-2, IA-3, AAT Assignments, Labs, Seminars).
  - Rapid tabular marks entry with absent student handling and boundary validations (0 <= mark <= max_marks).
  - Component locking prevents post-approval tampering.
- **Automated SEE Eligibility Verification:**
  - Dynamic cross-check joining Phase 4 Attendance compliance (>= 75% condoned) with Phase 5 CIE passing thresholds (>= 20/50).
  - Flags detained students (`DETAINED_ATTENDANCE` or `DETAINED_CIE` / Grade `NE`).
  - Hall Ticket Eligibility Roster with filtering and instant CSV export.
- **Semester End Examinations (SEE) & VTU 10-Point Absolute Grading:**
  - Session schedules (Regular, Supplementary, Fast-Track) with publication state machine: `DRAFT` &rarr; `SUBMITTED` &rarr; `MODERATED` &rarr; `APPROVED` &rarr; `PUBLISHED` &rarr; `LOCKED`.
  - Absolute 10-point scale: O (10), A+ (9), A (8), B+ (7), B (6), C (5), P (4), F (0), NE (0), AB (0).
  - Raw-to-scaled paper normalization (100 raw &rarr; 50 scaled).
- **Departmental Moderation & Immutable Audit Logs:**
  - Moderation adjustments increment version number (`version=2`, `is_latest=True`, archiving previous record with `is_latest=False`).
  - `ResultRevisionLog` permanently records pre/post totals, old/new letter grades, regulatory justification, and authorizing committee member.
- **Student Grade Cards & Institutional Gazette:**
  - Official Semester Grade Card displaying published results, credit points, and real-time SGPA calculation.
  - Institutional Marks Ledger and Result Gazette with multi-parameter filtering and full CSV export.

---

## Phase 6: Outcome-Based Education (OBE) & NBA Accreditation Foundation

Phase 6 implements a comprehensive, audit-ready OBE attainment engine and NBA Criterion 3 evidence vault:
- **11-PO / 12-PO Framework Coexistence:**
  - Full regulatory support for pre-2025 schemes (12 POs, including PO12 Life-long Learning) and 2025+ schemes (11 POs).
  - Strict model validation preventing PO12 assignment to 11-PO programs or course outcomes.
  - Side-by-side PO directory and framework viewer with scheme provenance.
- **PEO, PSO, and Bloom's Taxonomy Course Outcomes (CO):**
  - Program Educational Objectives (PEOs) and Program Specific Outcomes (PSOs) for accredited engineering programs.
  - Course Outcomes linked to Bloom's Revised Taxonomy (L1 Remember to L6 Create) with baseline target percentages (default 60%) and NBA target levels (2.5 / 3.0).
- **CO-to-PO/PSO Articulation Matrix:**
  - Mapping matrix supporting correlation levels 1 (Slight/Low), 2 (Moderate/Medium), and 3 (Substantial/High).
  - Enforced pedagogical justification for every outcome correlation.
  - Interactive matrix editing workspace with real-time row averages and regulatory validation.
- **Configurable Attainment Policies & Assessment Target Mapping:**
  - Configurable attainment policy: default 80:20 Direct/Indirect split and 50:50 CIE/SEE direct component split.
  - NBA 3-point rubric thresholds (Level 1: &ge;50%, Level 2: &ge;60%, Level 3: &ge;70% students reaching target).
  - `AssessmentCOTarget` bridging Phase 5 CIE assessment components directly to specific Course Outcomes.
- **Course Attainment Engine & Weighted PO Matrix:**
  - Automated direct attainment calculation from CIE marks and normalized SEE results combined with indirect course exit surveys.
  - Mathematically sound PO attainment projection:
    $$\text{PO}_j = \frac{\sum_i (\text{CO}_i \times \text{Mapping}_{ij})}{\sum_i \text{Mapping}_{ij}}$$
  - Versioned, immutable calculation runs (`CourseAttainmentRun`) with peer review and HOD/IQAC approval workflows.
  - Tabular report view and instant CSV export for SAR documentation.
- **NBA Self-Assessment Report (SAR) Criterion 3 Evidence Vault:**
  - Evidence records mapped to NBA Criterion 3 sub-criteria with file upload, ownership, peer review remarks, and approval states.
- **Seed Command & Automated Tests:**
  - Seed command `seed_phase6_data` populates official POs, PEOs, PSOs, COs, matrices, policies, attainment runs, and evidence.
  - Comprehensive unit test suite covering framework coexistence, boundary validations, matrix formulas, immutability, and role-based access.

---

## Phase 7: Historical Data Migration, Scheme Preservation & Provenance

Phase 7 delivers a dedicated historical ingestion and audit engine with regulatory compliance:
- **Spreadsheet Ingestion (CSV & XLSX):**
  - High-performance parsing supporting both CSV (with UTF-8 / BOM / Latin-1 auto-decoding) and native Excel (`.xlsx` using OpenPyXL).
  - Previews top rows, validates headers, and cleans whitespace and type irregularities.
- **Intelligent Column Mapping:**
  - Auto-suggests column alignments using fuzzy header heuristics across 5 academic entity schemas (Students, Courses, CO-PO Matrices, Exam Results, Faculty Assignments).
  - Live preview mapping UI displays sample file values alongside application field selectors with mandatory field enforcement.
- **11-PO / 12-PO Framework Preservation & Coexistence:**
  - Pre-2025 schemes: Fully validates and retains 12-PO framework correlations (PO1 through PO12).
  - 2025+ schemes: Enforces strict 11-PO framework boundary (PO1 through PO11), automatically catching and rejecting invalid PO12 attempts as validation errors.
  - Zero-fabrication rule strictly respected.
- **Conflict Detection & Non-Destructive Dry-Run:**
  - Detects duplicate keys within the batch file itself (intra-batch duplicates).
  - Queries database tables to prevent silent overwrites or mutation of existing institutional records.
  - Generates downloadable CSV error logs with row numbers, raw inputs, and detailed error messages.
- **Safe Partial Commit & Full Provenance:**
  - Atomic transactions with support for safe partial commits (committing valid rows while isolating rejected rows).
  - Immutable `HistoricalProvenanceRecord` created for every imported entity, capturing source filename, row number, and verbatim input snapshot.
  - Section 5.10 Authorized Manual Entry interface for exceptional historical records with mandatory institutional justification.

---

## Phase 8: NBA Accreditation, Evidence Readiness & SAR Reporting

Phase 8 delivers an accredited institutional control center for Self-Assessment Reports and evidence auditing:
- **Official 10 NBA Criteria & Sub-criteria:**
  - Tier-II (Affiliated Colleges) and Tier-I (Autonomous) criteria structures with official point allocations.
  - Sub-criteria modeling: 3.1 (CO-PO correlations, 20 marks), 3.2 (CO attainment, 50 marks), and 3.3 (PO/PSO attainment, 50 marks).
- **Evidence Readiness Matrix & Audit Dashboard:**
  - Discrete checklist checkpoints for every sub-criterion with readiness status (`MISSING`, `IN_PROGRESS`, `SUBMITTED`, `VERIFIED`).
  - Mathematical readiness meter: $\text{Readiness \%} = (\text{Verified Checkpoints} / \text{Total Required}) \times 100$.
  - Visual status progress bars and actionable deficiency reports.
- **Automated NBA SAR Criterion 3 Generation:**
  - **Table B.3.1.1**: Course Outcomes with Revised Bloom's Taxonomy cognitive levels and targets.
  - **Table B.3.1.2**: Articulation Matrix with correlation levels (1, 2, 3) and mandatory pedagogical justifications.
  - **Table B.3.1.3**: Program Articulation Matrix (All Courses across curriculum &times; all POs/PSOs).
  - **Table B.3.2.2**: Course Outcomes Attainment Record for all courses in CAY session.
  - **Table B.3.3.2**: Program Outcomes and PSOs Evaluation Summary Matrix with Direct (80%), Indirect (20%), and Target Benchmark Gaps.
- **Strict 11-PO / 12-PO Framework Coexistence in SAR Reports:**
  - Pre-2025 schemes strictly display 12 PO columns (PO1 through PO12).
  - 2025+ schemes strictly enforce 11 PO columns (PO1 through PO11), never emitting PO12 or synthetic outcomes.
- **Zero Fake Metrics & Missing Data Diagnostics:**
  - Transparent diagnostic engine highlighting unmapped outcomes, uncalculated courses, or missing marks.
  - Diagnostic warnings CSV export for institutional corrective planning.
- **Versioned Snapshots & Immutability Freezing:**
  - Every calculation creates an immutable versioned snapshot (`SARDraftSnapshot` v1, v2...).
  - Freezing mechanism permanently locks approved snapshots (`is_locked=True`, status `FROZEN_LOCKED`). Mutating a locked snapshot raises validation errors.
- **Multi-Stage Human Peer-Review Sign-off Workflow:**
  - Multi-tier formal verification: Program In-Charge &rarr; HOD Endorsement &rarr; IQAC Review &rarr; Principal Freeze.
  - Full audit trail logging reviewer role, verdict, checklist confirmations, and substantive critique notes.
- **Print & CSV Export Services:**
  - Print-friendly layout styled with `@media print` CSS for official university and NBA review booklet generation.
  - Instant CSV downloads for Table 3.1.3, Table 3.2.2, Table 3.3.2, and Diagnostic Warnings.

---

## Phase 9 (Module 1): IQAC, Institutional Committees & Academic Events

Implements institutional quality governance and academic event tracking (`apps.iqac`):
- **Committees & Membership Rosters:** Central IQAC, PAC, DAB, and statutory cells supporting both internal ERP users and external/industry nominees.
- **Meetings, Minutes & Action Tracking:** Structured agendas, quorum attendance, formal resolutions, immutable sign-off (`APPROVED`), and assignee-tracked action items with overdue detection and completion evidence enforcement.
- **FDPs, Workshops, Seminars & Participation Registers:** Category-tagged events with outcome summaries, participant attendance/certificate issuance, feedback ratings (`1..5`), and CSV exports.
- **Quality Initiatives & NBA Evidence Linkage:** Continuous improvement reforms with documented impact evidence and one-click promotion to `NBAEvidenceRecord`.
- **Versioned IQAC Annual Reports (AQAR):** Reproducible snapshots strictly computed from persisted records with immutable locking (`freeze()`) and CSV export.

---

## Phase 9 (Module 2): Research, Innovation, Patents & Student Projects

Implements institutional R&D and student capstone workflows (`apps.research`):
- **Publications Verification:**Tracks SCI, Scopus, UGC CARE, and conference papers with ISSN/DOI traceability and HOD/IQAC verification for NBA Criterion 5.
- **Sponsored Grants & Consultancy:** Tracks sanctioned vs received INR amounts, deliverables, and completion audits.
- **Patents & IP Filings:** Tracks filed, published, examined, and granted patents with filing/grant date validation.
- **Scheme-Aware Student Projects:** Enforces strict 11-PO (2025+) vs 12-PO (pre-2025) PO alignment validation (rejects `PO12` on 2025+ projects), team rosters, guide/PAC evaluation, CSV exports, and NBA Evidence promotion.

---

## Phase 9 (Module 3): Training, Internships & Placements

Implements placement cell operations and student career progression (`apps.placements`):
- **Recruiting Partners & Drives:** Tiered recruiter profiles, full-time/internship/PPO drives, program restrictions, and minimum CGPA cutoffs.
- **Eligibility-Enforced Applications & Offer Verification:** Server-side verification of student CGPA and program eligibility on applications, offer letter reference logging, and Coordinator/HOD verification.
- **Student Internships & Mentor Evaluation:** Record-level student isolation, mandatory completion report check before grading, and faculty mentor scoring.
- **Pre-Placement Trainings & NBA Criterion 4 Linkage:** Bootcamp/training logs, CSV exports, and one-click promotion of drive offers/internships to `NBAEvidenceRecord`.

---

## Phase 9 (Module 4): Library, Laboratories & Asset Inventory

Implements learning resource circulation and laboratory/asset governance (`apps.library`):
- **Library Catalogue & Atomic Circulation:** Resource holdings (`TEXTBOOK`, `REFERENCE_BOOK`, `JOURNAL`, `E_RESOURCE`), atomic issue/return stock guards (`select_for_update()`), overdue detection, and personal loan isolation (`/library/my-loans/`).
- **Laboratories & Utilization Logs:** Department laboratories, seating capacity, safety audit compliance status, utilization session logs, and NBA Criterion 6 evidence promotion.
- **Asset Inventory & Maintenance Logs:** Equipment valuation, warranty tracking, preventive/calibration/repair logs with automatic asset condition syncing, and CSV exports.

---

## Phase 9 (Module 5): Targeted Notices, Service Requests & In-App Notifications

Implements institutional communication and formal service request approvals (`apps.notifications`):
- **Targeted Notices & Fan-Out Alerts:** Role/department/program/cohort circular visibility filtering (`is_visible_to`) and atomic in-app notification fan-out on publication.
- **Service Requests & Approval State Machine:** Bonafide, NOC, duty leave, transcript, and lab-access requests with `RequestActionLog` audit history, mandatory rejection remarks, and automatic requester notifications.
- **Recipient-Isolated Notification Inbox:** Live navbar unread count (`unread_notifications` context processor) and strict per-user read/unread isolation.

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
