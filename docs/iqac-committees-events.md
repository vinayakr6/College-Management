# IQAC, Institutional Committees & Academic Events (`apps.iqac`)

**Phase 9 — Module 1** implements institutional governance, Internal Quality Assurance Cell (IQAC) workflows, academic events/FDPs, quality improvement initiatives, and versioned IQAC annual quality reports per Section 5.11 of `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.

---

## 1. Domain Architecture

| Model | Purpose | Key Integrity & Workflow Rules |
| :--- | :--- | :--- |
| `Committee` & `CommitteeMember` | Models Central IQAC, PAC, DAB, Anti-Ragging, Academic Audit, and Grievance cells | Supports both institutional ERP users and external/industry experts (`clean()` prevents blank member records) |
| `CommitteeMeeting` | Agendas, attendance quorum, minutes, resolutions, and sign-off | Approval (`APPROVED`) requires recorded minutes; approved minutes become immutable (`MeetingUpdateView` blocks edits) |
| `MeetingActionItem` | Follow-up tasks with assignee, due date, and completion evidence | Marking `COMPLETED` requires `completion_notes`; tracks overdue items dynamically |
| `AcademicEvent` & `EventParticipation` | FDPs, workshops, seminars, conferences, IQAC awareness sessions | Enforces `end_date >= start_date`; report approval requires `outcomes_summary`; feedback rating bounded `1..5` |
| `QualityInitiative` | Continuous improvement reforms across curriculum, pedagogy, and assessment | Marking `IMPLEMENTED`/`SUSTAINED` requires documented `impact_evidence` |
| `IQACAnnualReport` | Versioned AQAR-aligned annual quality snapshot | Compiles strictly from persisted records (zero fake metrics); `freeze()` permanently locks snapshot |

---

## 2. Accreditation & Security Integration

- **NBA Evidence Vault Bridge (`CreateNBAEvidenceFromIQACView`)**: Approved meeting minutes, approved FDP/event reports, and quality initiatives can be promoted directly into `apps.obe.models.NBAEvidenceRecord` with full traceability.
- **Server-Side Role & Record-Level Authorization**:
  - `STUDENT`: Blocked (`403 Forbidden`) from internal IQAC dashboards, committees, meeting minutes, initiatives, and reports; allowed read-only browsing of the `/iqac/events/` catalog.
  - `FACULTY`: Can browse IQAC records, schedule meetings, plan events, record participations, and update **only action items assigned to them** (`403 Forbidden` if attempting to modify another user's action item).
  - `SUPER_ADMIN`, `PRINCIPAL`, `HOD`, `IQAC_NBA`: Authorized to constitute committees, approve meeting minutes, approve event reports, and compile/freeze annual reports.
- **Audit Trail**: Every committee change, meeting approval, action item closure, NBA evidence promotion, report generation, and CSV export records an `AuditEvent`.

---

## 3. Commands & Verification

```powershell
# Apply migrations
.\.venv\Scripts\python.exe manage.py makemigrations iqac
.\.venv\Scripts\python.exe manage.py migrate

# Seed synthetic committees, meetings, FDPs, quality initiatives & annual report
.\.venv\Scripts\python.exe manage.py seed_iqac_data

# Run IQAC automated tests
.\.venv\Scripts\python.exe manage.py test apps.iqac
```
