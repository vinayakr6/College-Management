# College ERP Project Reference --- Python, HTML, CSS & JavaScript

**Purpose:** This is the main reference file for building the College
ERP with Antigravity in VS Code. Save it in the repository as
`docs/COLLEGE_ERP_PROJECT_REFERENCE.md` and ask Antigravity to read it
before every phase.

**New approach:** Replace the earlier Node.js/TypeScript/Docker-first
plan with a Python/Django application. Start locally without Docker,
then prepare for college LAN deployment.

> **Official-policy rule:** NBA, VTU, and institution-specific rules
> must come from verified official or institution-approved documents.
> Never invent PO wording, accreditation requirements, grading rules,
> attainment formulas, or report templates.

## 1. Project vision

Build an integrated College ERP, academic management, Outcome-Based
Education (OBE), NBA accreditation, and VTU scheme/regulation platform
that supports: - Current and historical academic records. - Versioned
curricula, regulations, outcome frameworks, calculations, and reports. -
Safe Excel/CSV migration of historical records. - NBA evidence
collection and traceability. - Secure role-based access and audit
history. - Local development without Docker, followed by controlled
college LAN deployment. - Real persisted workflows, not disconnected
mock screens.

## 2. Technology stack

Use this simple stack unless an approved architecture decision justifies
a change: - **Backend:** Python + Django. - **Frontend:** Django
templates, HTML, CSS, and vanilla JavaScript. - **Local database:**
SQLite initially; no separate database server required. -
**LAN/production database:** PostgreSQL, introduced and tested in a
separate deployment phase. - **Authentication:** Django's built-in
authentication and password hashing. - **Authorization:** Django
groups/permissions plus server-side record-level checks. - **Files:**
persistent local file storage with access checks and backup
procedures. - **Tests:** Django unit and integration tests; add browser
end-to-end tests when useful. - **Version control:** Git and GitHub. -
**Deployment:** Python virtual environment for development;
production-ready WSGI server for deployment.

Keep the first version simple: - No Docker requirement. - No Node.js
requirement for the basic application. - No separate frontend/backend
services or microservices. - Use SQLite only for local development, not
as a shared multi-user college LAN production database. - Do not expose
Django's development server as the production server.

## 3. Suggested repository structure

Adapt to existing code; do not overwrite working files without a plan.

``` text
college-erp/
  manage.py
  requirements.txt
  .env.example
  .gitignore
  README.md
  config/
    settings.py
    urls.py
    wsgi.py
  apps/
    accounts/
    institution/
    academics/
    students/
    faculty/
    timetable/
    attendance/
    assessment/
    examinations/
    obe/
    nba/
    historical_import/
    iqac/
    research/
    placements/
    library/
    notifications/
  templates/
    base.html
    registration/
  static/
    css/
    js/
  media/                 # uploaded files; never commit
  docs/
    COLLEGE_ERP_PROJECT_REFERENCE.md
    architecture.md
    security.md
    data-model.md
    historical-data-import.md
    nba-obe-configuration.md
    lan-deployment.md
    backup-restore.md
    decisions/
```

Create apps incrementally when needed rather than generating every
module in Phase 1.

## 4. Roles and access control

Use Django authentication, groups, permissions, and server-side checks.
Hiding a button in HTML is not authorization.

Role concepts: - **Super Administrator:** system configuration and
user/role administration. - **Principal / Management:** approved
institution-level dashboards and reports. - **HOD / Department
Coordinator:** department records, reviews, approvals, reports. -
**Faculty:** assigned courses, attendance, assessment, CO mapping,
evidence. - **Exam Cell:** exam schedules, marks, results, publication
workflows. - **IQAC / NBA Coordinator:** criteria, evidence, OBE
reports, SAR drafts, reviews. - **Librarian / Lab / Placement / Research
Coordinators:** assigned module operations. - **Student:** permitted
personal records, attendance, results, notices, requests. - **Auditor /
Read-only Reviewer:** explicitly scoped read-only access.

Use least privilege. Check access to individual records and uploaded
files, not only pages. Add approval workflows for sensitive actions.

## 5. Functional modules

### 5.1 Institution and academic structure

Institution, departments, programs, branches, semesters, sections,
batches, academic years, cohorts, and academic calendar. Link each
cohort to the applicable scheme/regulation version.

### 5.2 Student information

Student profiles, admission details, program/cohort, enrollment status,
academic history, protected attachments, bulk import, validation, and
duplicate detection. Preserve each student's original cohort and scheme.

### 5.3 Faculty and HR

Faculty profiles, department, designation, qualifications, workload,
course assignments, professional development, research, and
institutional responsibilities. Restrict sensitive HR data.

### 5.4 Curriculum and VTU scheme management

Versioned schemes, regulations, curriculum structures, courses, credits,
categories, and effective admission cohorts. Version grading,
examination, credit, and progression policies. Store source documents
and verification status. Never silently apply a new scheme to old
cohorts.

### 5.5 Timetable and calendar

Timetables with revision history; faculty, room/lab, section, and course
constraints; conflict detection; academic calendar events.

### 5.6 Attendance

Course/session-level attendance, faculty entry, correction/approval
workflow, student views, configurable calculation rules, and change
history.

### 5.7 Assessment, marks, and examinations

Internal assessments, assignments, labs, projects, and examinations;
configurable assessment schemes; marks entry, validation, moderation,
approval, and publication states. Retain calculation inputs and policy
versions. Do not silently overwrite approved results.

### 5.8 OBE and NBA

Versioned PEO, PO, PSO, and CO definitions; CO-to-PO/PSO mapping;
configurable direct/indirect attainment inputs, formulas, thresholds,
and weights; dashboards; evidence mapped to criteria/sub-criteria;
owners, reviewers, due dates, approvals, and comments; SAR/report drafts
from verified templates; traceability from reported figures to source
records, formulas, and evidence; missing-data/readiness dashboard.
Generated reports require authorized human review.

### 5.9 Critical requirement: 11 POs and 12 POs

-   **2025 scheme onwards:** support an 11-PO framework.
-   **Schemes before 2025:** support a 12-PO framework.
-   Verify exact official wording, effective dates, and applicability
    against institution-approved source documents before configuring
    these frameworks.
-   Previous records must be enterable and importable, including old
    cohorts, courses, CO mappings, attainment inputs, and accreditation
    evidence.

Do not hard-code a single global PO list. Store versioned PO frameworks
and PO definitions linked to the relevant scheme/cohort and
accreditation context.

Required behavior: 1. Pre-2025 schemes can use their configured 12 POs,
including PO12. 2. 2025-onward schemes can use their configured 11 POs.
3. Both versions coexist in one installation. 4. Mappings, calculations,
dashboards, and reports use the correct framework. 5. Never create a
fake PO12 for an 11-PO framework. 6. Never silently delete, rename,
renumber, or remap historical outcomes. 7. Recalculations create a new
version and retain prior results and policy versions. 8. Flag missing
historical data; never fabricate it. 9. Show scheme/framework version in
forms and reports. 10. Test coexistence and ensure the frameworks cannot
contaminate each other's data.

### 5.10 Historical data migration

Build a dedicated XLSX/CSV import workflow when the core data model is
ready: - Upload and preview rows. - Map source columns to application
fields. - Map schemes, courses, and outcomes. - Validate required
fields, duplicates, dates, and relationships. - Show dry-run results
before committing. - Report row-level errors/warnings and allow
downloads. - Record import batch, source filename, user, timestamp, and
mapping configuration. - Support safe re-import; never silently
overwrite records. - Allow authorized manual entry for exceptional
records. - Preserve source provenance where institutional policy
permits.

Historical data may include student/cohort/program information, old
schemes/courses, CO definitions and 12-PO mappings,
assessments/marks/results, attainment inputs, faculty-course
assignments, committee records, evidence, and prior SAR material.

### 5.11 IQAC, committees, and events

Committee membership, meetings, agendas, minutes, action items, events,
workshops, seminars, FDPs, participation records, quality initiatives,
annual reports, and evidence.

### 5.12 Research, innovation, and placements

Publications, projects, grants, patents, consultancy, student projects,
internships, placements, evidence, and reports.

### 5.13 Library, laboratories, and assets

Library records as scope permits; lab equipment, inventory, maintenance,
utilization, safety, asset allocation, and audit history.

### 5.14 Notices, requests, and notifications

Targeted notices, request/approval workflows, and in-app notifications
first. Add email/SMS integrations later if needed.

## 6. Security and privacy

-   Use Django's built-in authentication/password hashing; do not build
    password storage yourself.
-   Keep `SECRET_KEY`, database credentials, and other secrets out of
    source control.
-   Use environment variables or a suitable secret store for deployment.
-   Configure `DEBUG=False`, allowed hosts, HTTPS, secure cookies, CSRF
    protections, and production settings for deployment.
-   Enforce authorization server-side for every protected view, export,
    and file.
-   Validate uploaded file type/size and prevent unauthorized direct
    access.
-   Audit important logins, role changes, sensitive edits, imports,
    approvals, exports, and calculations.
-   Use synthetic data for development and tests.
-   Never commit real student/faculty data, local database files, media
    uploads, or secrets.
-   Follow institutional privacy and retention policies.
-   Test backup restoration before live use.

## 7. UX requirements

Responsive desktop/tablet pages; consistent navigation; accessible
labels; useful validation, empty, loading, error, and permission-denied
states; search, filtering, sorting, and pagination; no fake metrics or
inert buttons; traceable dashboard figures.

## 8. Testing and quality requirements

For each feature add tests for business rules, views, permissions,
validation, persistence, migrations, and imports/exports where
applicable. Include tests for unauthorized access and record-level
access boundaries. Document actual test results.

Required 11/12-PO tests: - 2025-onward scheme uses configured 11-PO
framework. - Pre-2025 scheme uses configured 12-PO framework. - Both
coexist. - Mappings, calculations, and reports use the correct
framework. - Adding a scheme does not mutate historical mappings. -
Missing values are flagged, not fabricated. - Recalculation preserves
old versions. - PO12 is available for applicable old schemes and not
forced into 11-PO schemes.

## 9. Development and deployment

### Local

Use Python `venv`, SQLite, synthetic data, Django migrations, and tests.
Document exact commands. Do not expose Django's development server
publicly.

### GitHub

Ignore `.venv`, `.env`, SQLite database files, media uploads, caches,
and secrets. Commit stable checkpoints in small increments. Add GitHub
Actions once the basic app is stable. Never commit real institutional
data.

### College LAN

Plan a separate, tested move to PostgreSQL; use a production-ready WSGI
server; persistent storage; secure settings and secrets; access
restrictions/firewall; HTTPS as required by college IT; scheduled
backups and restore drills; logs, monitoring, upgrade/rollback
documentation. Do not expose publicly by default. SQLite is for local
development, not shared multi-user production.

------------------------------------------------------------------------

## 10. Rebuilt implementation phases

### Phase 0 --- Inspection and planning

**Goal:** Understand the repository and approve a plan without rewriting
working code.

Deliverables: - Repository inventory/status. - Python/Django
architecture and data-model outline. - Security/threat considerations. -
Phased plan and acceptance criteria. - List of official
NBA/VTU/institutional documents needed. - Decision log.

If the old Node/Docker project exists, ask Antigravity for a migration
plan before removing or replacing files.

### Phase 1 --- Python/Django foundation

**Goal:** A minimal working application locally without Docker.

Deliverables: - Python virtual environment and `requirements.txt`. -
Django project/settings and SQLite configuration. - `.env.example`,
`.gitignore`, and README. - Minimal accounts/institution structure only
where needed. - Login/logout and protected home page. - Django
groups/permissions and server-side authorization. - Safe administrator
setup instructions. - Basic audit-event foundation. - Migrations,
synthetic development data, and tests. - Exact Windows PowerShell
commands to install, run, and test. - No Docker or Node.js requirement.

**Acceptance criteria** - App starts locally from documented commands. -
Login/logout works. - Anonymous users cannot access protected pages. -
Server-side permissions work. - Migrations apply cleanly. - Tests and
Django system checks pass. - `.env`, local database, media, and secrets
are excluded from Git. - No real personal data or production secrets are
committed.

### Phase 2 --- Institution structure, schemes, and user administration

Departments, programs, academic years, cohorts, semesters, sections,
user administration, versioned schemes/regulations, cohort
applicability, and source/verification metadata. Test permissions and
historical scheme preservation.

### Phase 3 --- Students, faculty, and curriculum

Student records, enrollment, faculty profiles, courses, course
offerings, assignments, search/filter/pagination, validation, audit
history, and safe CSV import/export. Preserve original cohort and
scheme.

### Phase 4 --- Timetable and attendance

Academic calendar, timetable and conflict detection, attendance
entry/correction/approval, student attendance views, versioned
attendance policies, and tests.

### Phase 5 --- Assessments, marks, and examinations

Assessment schemes, marks, examination workflows,
review/approval/publication states, versioned calculations, history,
exports, and tests.

### Phase 6 --- OBE and NBA foundation

PEO/PO/PSO/CO, versioned 11-PO and 12-PO frameworks, CO-to-PO/PSO
mappings, configurable attainment policies, versioned calculation runs,
evidence, and criterion review workflow. Verify official
definitions/formulas before configuration.

### Phase 7 --- Historical data migration

XLSX/CSV preview, column mapping, scheme/framework mapping, validation,
dry-run, duplicate detection, row-level errors, import batch tracking,
safe commit, provenance, and tests.

### Phase 8 --- NBA/IQAC dashboards and reporting

Evidence readiness, traceable attainment dashboards, configurable
report/SAR drafts using verified templates, relevant filters, exports,
missing-data warnings, human review, and versioned reports.

### Phase 9 --- Remaining college modules

Add prioritized modules one at a time: committees, IQAC, events,
research, placements, library/labs/assets, requests, and notifications.
Each must have real workflows, permissions, migrations, tests, and
documentation.

### Phase 10 --- Security hardening and LAN deployment

Production settings, PostgreSQL deployment rehearsal, production WSGI
server, restricted network access, HTTPS as appropriate, secret
handling, backup/restore test, upgrade/rollback guide, monitoring,
permission review, dependency checks, performance checks, and go-live
checklist.

------------------------------------------------------------------------

## 11. Antigravity prompts

### General instruction for every session

> Read `docs/COLLEGE_ERP_PROJECT_REFERENCE.md` and relevant phase
> documents before coding. Inspect the current code before editing.
> Implement only the requested phase or small vertical slice. Use
> Python/Django, HTML, CSS, and vanilla JavaScript. Do not require
> Docker. Use SQLite for local development until the separate PostgreSQL
> deployment phase. Preserve working code. Do not invent NBA/VTU
> policies. Keep 11-PO and 12-PO frameworks versioned and scheme-aware.
> Add migrations, server-side permissions, tests, and documentation. Run
> checks and report actual results. Ask before destructive changes or
> major architecture changes.

### Phase 0 prompt

> Read this reference. Inspect the repository without overwriting
> working code. Report its current state, propose a Python/Django
> architecture and phased plan, identify decisions requiring verified
> NBA/VTU documents, and define acceptance criteria. Do not implement
> business modules yet. Save the approved plan in `docs/`.

### Phase 1 prompt

> Implement Phase 1 only from `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.
> Build a minimal working Django application using Python, HTML
> templates, CSS, and vanilla JavaScript. Use SQLite locally and do not
> require Docker or Node.js. Add login/logout, a protected home page,
> server-side permissions, initial role configuration, basic audit
> events, migrations, safe synthetic data, `.env.example`, `.gitignore`,
> and README with exact Windows PowerShell commands. Add tests for
> login, logout, protected access, and permissions. Run migrations,
> tests, and Django system checks; fix failures and report changed
> files, commands, actual results, and known gaps. Do not start student,
> attendance, examination, NBA, or VTU business modules yet.

### Phase 2 prompt

> Implement Phase 2 only: institution structure, academic years,
> cohorts, departments, programs, semesters, and versioned
> scheme/regulation records. Link applicability to cohorts and preserve
> historical versions. Store source and verification metadata. Add
> permissions, migrations, tests, and documentation. Do not invent
> official VTU rules.

### Phase 3 prompt

> Implement Phase 3 only: student/faculty records, enrollment, course
> catalogue, course offerings, and assignments. Preserve original
> cohorts and schemes. Add validation, access controls, audit history,
> forms, and tests. Use synthetic data.

### Phase 4 prompt

> Implement Phase 4 only: academic calendar, timetable, conflict
> detection, attendance entry/correction/approval, and student
> attendance views. Add permissions, audit history, tests, and
> documentation. Keep calculation policies configurable and versioned.

### Phase 5 prompt

> Implement Phase 5 only: assessments, marks, examination workflows,
> review/approval, publication states, and configurable versioned
> calculations. Link rules to the applicable scheme. Preserve approved
> history and test validation and permissions.

### Phase 6 prompt

> Implement Phase 6 only: PEO, PO, PSO, CO definitions; versioned PO
> frameworks; CO-to-PO/PSO mappings; configurable attainment policies;
> calculation runs; and evidence/review foundations. Support 11 POs for
> 2025-onward schemes and 12 POs for previous schemes after official
> definitions/applicability are verified. Both must coexist. Never
> fabricate missing outcomes or attainment. Add tests for coexistence,
> mappings, calculations, and historical preservation.

### Phase 7 prompt

> Implement Phase 7 only: safe historical XLSX/CSV import with preview,
> column mapping, scheme/framework mapping, validation, dry-run,
> duplicate detection, row-level errors, import batches, and safe
> commit. Preserve provenance; never fabricate missing data or silently
> overwrite records. Add valid, invalid, duplicate, and partial-import
> tests.

### Phase 8 prompt

> Implement Phase 8 only: NBA/IQAC dashboards, evidence readiness,
> traceable attainment reports, and SAR drafts using verified templates.
> Filter by relevant cohort, scheme, framework, course, year, and
> accreditation cycle. Show missing-data warnings and retain
> calculation/report versions. Require human review.

### Phase 9 prompt

> Implement one remaining module at a time, chosen with me before
> coding. Reuse authentication, permissions, audit, evidence, and
> reporting. Every module must have persisted workflows, migrations,
> tests, and documentation. Avoid disconnected placeholder pages.

### Phase 10 prompt

> Review the application for LAN deployment. Prepare production
> settings, PostgreSQL deployment, production-ready WSGI server,
> restricted network access, HTTPS as appropriate, secret handling,
> backup/restore tests, upgrade/rollback instructions, monitoring, and
> security review. Do not expose the app publicly by default or use
> Django's development server in production. Report unresolved risks
> honestly.

------------------------------------------------------------------------

## 12. Typical first-run commands on Windows PowerShell

Antigravity must adapt commands to the actual repository. For a new
Django app, a typical sequence is:

``` powershell
py --version
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py check
python manage.py test
python manage.py runserver
```

Open `http://127.0.0.1:8000/` locally. Follow the actual README if
commands differ. If PowerShell blocks activation, do not weaken
machine-wide security settings; use a documented safe workaround or
invoke the environment's Python executable directly.

## 13. Definition of done

A feature is complete only when it has a real persisted workflow,
server-side validation/authorization, appropriate audit history,
migrations, clear error/empty states, tests for success and failure,
documentation, no secrets or real personal data, and a verified test
run.

## 14. Official documents to collect

Before configuring real rules, collect: - Applicable NBA manuals,
criteria, templates, and official outcome definitions. - VTU
schemes/syllabi and regulations for each cohort. - Institution-approved
curriculum and course files. - Assessment, grading, examination, and
attainment policies. - Existing SARs, OBE spreadsheets, course files,
and historical records. - Institutional privacy, retention, LAN
security, backup, and access-control policies.

Record each source's title, issuing organization, version/effective
date, location, verification date, and approver. Keep a decision log.

## 15. Practical working method

1.  Back up the current repository.
2.  Save this file as `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.
3.  Ask Antigravity to inspect the existing Node/Docker project and
    propose a migration plan to Python/Django.
4.  Approve the plan before deleting or replacing files.
5.  Build Phase 1 locally without Docker.
6.  Run checks and tests after every increment.
7.  Commit stable checkpoints to GitHub.
8.  Use synthetic data until security is verified.
9.  Configure NBA/VTU rules only from verified documents.
10. Test 11-PO/12-PO coexistence and historical imports before
    accreditation use.
11. Rehearse backup restoration before live deployment.
12. Update this reference when approved decisions change.

**Guiding principle:** Prefer a simple, secure Django monolith that
works locally without Docker. Preserve historical academic truth,
version changing policies, make calculations reproducible, and treat
official documents---not AI guesses---as authoritative.
