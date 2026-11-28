# Training, Internships & Placements (`apps.placements`)

**Phase 9 — Module 3** manages corporate recruiting partners, campus placement/internship drives, eligibility-validated applications, offer verification, mandatory VTU student internships, pre-placement training programs, and NBA Criterion 4 evidence integration per Section 5.12 of `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.

---

## 1. Domain Models & Business Rules

| Model | Purpose | Enforced Validation & Integrity Rules |
| :--- | :--- | :--- |
| `RecruitingPartner` | Industry recruiters & internship hosts | Categorized by tier (Product, Service, Core Engineering, Startup, Higher Ed) |
| `PlacementDrive` | Campus recruitment & PPO tracks | `application_deadline <= drive_date`; `0 <= min_cgpa_cutoff <= 10`; positive CTC |
| `PlacementApplication` | Student screening & offer ledger | Enforces `reported_cgpa >= drive.min_cgpa_cutoff` and `student.program` eligibility; prevents duplicate applications |
| `StudentInternship` | Mandatory industrial training | `end_date >= start_date`; `EVALUATED` requires `report_submitted=True` and score (`0..100`) |
| `TrainingProgram` | Aptitude, DSA & mock interviews | Tracks trainer/vendor, focus area, participant totals, and academic year |

---

## 2. Server-Side Permissions & NBA Criterion 4 Integration

- **Role & Record-Level Isolation**:
  - `STUDENT`: Blocked (`403 Forbidden`) from the staff placement analytics dashboard, recruiting partner admin, and other students' internship dossiers (`403 Forbidden` on peer records). Students can browse `/placements/drives/`, submit eligibility-checked applications for themselves, and log/view their own internships without self-evaluation rights.
  - `FACULTY`: Can manage drives/trainings and evaluate internships where they are the assigned `faculty_mentor`.
  - `SUPER_ADMIN`, `PRINCIPAL`, `HOD`, `IQAC_NBA`: Verify offers (`offer_letter_ref` + `verified_by`), approve evaluations, and promote verified drive/internship outcomes into `NBAEvidenceRecord` (**Criterion 4: Students' Performance — 4.5**).

---

## 3. Commands

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations placements
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_placements_data
.\.venv\Scripts\python.exe manage.py test apps.placements
```
