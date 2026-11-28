# Research, Innovation, Patents & Student Projects (`apps.research`)

**Phase 9 — Module 2** tracks institutional and departmental research outputs, sponsored grants, industry consultancy, intellectual property/patents, and scheme-aware student capstone/mini projects per Section 5.12 of `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.

---

## 1. Domain Models

| Model | Purpose | Integrity & Regulatory Rules |
| :--- | :--- | :--- |
| `ResearchPublication` | Journal (SCI/Scopus/UGC), Conference, Book Chapters | Verifying for NBA Criterion 5 requires ISSN/ISBN or DOI/URL and `publication_date`; verified records are protected from unauthorized edits |
| `ResearchGrantConsultancy` | Sponsored grants (DST/AICTE/VGST), Consultancy, Seed Funds | `sanctioned_amount_inr > 0`; `amount_received_inr <= sanctioned_amount_inr`; `COMPLETED` requires deliverables summary |
| `PatentRecord` | IP & patent applications (`FILED`, `PUBLISHED`, `EXAMINED`, `GRANTED`) | `GRANTED` requires `grant_date >= filing_date` |
| `StudentProject` & `StudentProjectMember` | Major capstone, mini, hackathon, and societal projects | Explicitly linked to `Program` and `AcademicRegulationScheme`; **rejects `PO12` on 2025+ (11-PO) schemes** |

---

## 2. Security, Permissions & Evidence Bridge

- **Role & Record-Level Access Control**:
  - `STUDENT`: Blocked (`403 Forbidden`) from internal faculty R&D analytics, publications, and grants; permitted to browse `/research/projects/` and edit only their own active project synopsis prior to evaluation (cannot self-evaluate).
  - `FACULTY`: Can log publications, grants, patents, and projects, and edit only records where they are lead author/PI/inventor/guide (`403 Forbidden` on peers' records).
  - `SUPER_ADMIN`, `PRINCIPAL`, `HOD`, `IQAC_NBA`: Authorized to verify publications, evaluate projects, and promote records to `NBAEvidenceRecord`.
- **NBA Evidence Vault Bridge**: Promotes verified publications/grants/patents (Criterion 5) and evaluated student projects (Criterion 3) directly into `apps.obe.NBAEvidenceRecord`.
- **CSV Reporting**: Export endpoints for Publications, Grants/Consultancy, and Student Projects logged to `AuditEvent`.

---

## 3. Commands

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations research
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_research_data
.\.venv\Scripts\python.exe manage.py test apps.research
```
