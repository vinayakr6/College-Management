# Library, Laboratories & Asset Inventory (`apps.library`)

**Phase 9 — Module 4** implements library catalogue and circulation management, department laboratories with safety compliance tracking, asset/equipment valuation and maintenance logs, lab utilization registers, and NBA Criterion 6 evidence integration per Section 5.13 of `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.

---

## 1. Domain Models & Transactional Workflows

| Model | Purpose | Enforced Business & Integrity Rules |
| :--- | :--- | :--- |
| `LibraryResource` | Textbooks, reference books, journals, e-resources, theses | Enforces `total_copies >= 1` and `0 <= available_copies <= total_copies` |
| `BookCirculation` | Issue & return transactions | Uses `transaction.atomic()` and `select_for_update()` to prevent over-issuing when `available_copies == 0`; restores availability on return; flags overdue loans |
| `Laboratory` | Academic & research laboratories | Tracks room, seating capacity, faculty in-charge, safety compliance status, and last audit date |
| `AssetItem` | Computing, lab instruments, AV, furniture, safety gear | Tracks tag, serial number, purchase cost, quantity, warranty expiry, and operational condition |
| `AssetMaintenanceLog` | Preventive AMC, calibration, repair, safety inspection | Closing (`COMPLETED`) requires `completed_date >= reported_date` and `resolution_notes`; automatically syncs `AssetItem.condition` |
| `LabUtilizationLog` | Practical/research session utilization | Records hours used, student count, and pre-session safety briefing confirmation |

---

## 2. Security & NBA Criterion 6 Bridge

- **Role & Record-Level Isolation**:
  - `STUDENT`: Can search the read-only `/library/catalogue/` and view **only their own** `/library/my-loans/` borrow history; blocked (`403 Forbidden`) from circulation desk actions, laboratory rosters, asset financials, and maintenance logs.
  - `FACULTY` & `APPROVER_ROLES`: Manage catalogue circulation, register labs/assets, log maintenance/utilization, export CSV ledgers, and promote lab dossiers to `NBAEvidenceRecord` (**Criterion 6: Facilities and Technical Support**).

---

## 3. Commands

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations library
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_library_data
.\.venv\Scripts\python.exe manage.py test apps.library
```
