# Historical Data Migration, Scheme Preservation & Provenance Guide

## 1. Executive Overview

The **Historical Data Migration & Provenance Module** (`apps/historical_import`) provides an institutional workflow for safely ingesting legacy academic records from spreadsheets (Comma-Separated Values `.csv` and Microsoft Excel `.xlsx`) into the College ERP.

It strictly adheres to institutional accreditation requirements (NBA Criteria 1, 2, 3, and NAAC Criteria 1, 2) by enforcing:
1. **Zero-Fabrication Rule:** Missing historical data is never artificially fabricated or guessed.
2. **Non-Destructive Ingestion:** Pre-existing records are never silently overwritten or mutated.
3. **11-PO / 12-PO Coexistence:** Pre-2025 schemes preserve the configured 12-PO framework (PO1 through PO12) without truncation. Schemes 2025 onwards operate strictly under the 11-PO framework (PO1 through PO11), rejecting invalid PO12 mappings.
4. **Permanent Provenance:** Every imported student, course, CO-PO correlation, and mark creates an immutable `HistoricalProvenanceRecord` capturing the source filename, row number, importing administrator, timestamp, and verbatim raw data.
5. **Detailed Rejection Logging:** Failed and duplicate rows are downloadable as formatted CSV files with row-level error explanations, enabling fast reconciliation.

---

## 2. Multi-Stage Import Workflow

```
[ Step 1: Upload ] ───> [ Step 2: Column Mapping ] ───> [ Step 3: Dry-Run Validation ] ───> [ Step 4: Safe Commit ]
  Upload CSV/XLSX         Auto-suggest & confirm           Check duplicates, types,          Atomic commit
  Specify target entity    Target schema fields             11-PO/12-PO boundaries            Record provenance
  Select VTU scheme                                        Generate error report             Audit trail log
```

### Step 1: File Upload & Metadata
- Supports `.csv` (UTF-8, UTF-8 with BOM, Latin-1) and `.xlsx` (OpenPyXL engine).
- Captures migration title, target domain entity, default VTU regulation scheme, program, academic year, and provenance notes.

### Step 2: Column Mapping & Schema Alignment
- Intelligent fuzzy matching auto-detects common header variants (e.g. `Univ_Seat_No`, `USN`, `Roll_No` &rarr; `usn`).
- Displays live sample data from the first 5 rows of the uploaded file alongside mapping selectors.
- Server-side verification ensures that all mandatory fields are mapped before proceeding.

### Step 3: Non-Destructive Dry-Run Validation
- Parses the file in-memory and executes domain integrity checks without modifying production tables.
- **Intra-Batch Duplicate Detection:** Identifies duplicate keys repeated within the uploaded file.
- **Database Duplicate Detection:** Queries production tables to ensure existing records are not overwritten.
- **11-PO / 12-PO Framework Verification:**
  - When importing CO-PO mappings for pre-2025 schemes (e.g. 2018 or 2022 scheme), PO1 through PO12 are valid.
  - When importing for 2025+ schemes (11-PO), any mapping to PO12 is flagged as an error:
    `"PO12 is not valid for 2025+ scheme which strictly uses the 11-PO outcome framework."`
- **Rejection Log Download:** Administrators can download a CSV of rejected rows with exact error reasons to fix spreadsheet errors.

### Step 4: Safe Commit
- Two commit modes:
  - **Safe Partial Commit (Default):** Commits all valid rows while safely skipping error and duplicate rows.
  - **Strict Commit:** Requires zero validation errors and zero duplicate records; rolls back completely if any issue is detected.
- Creates `HistoricalProvenanceRecord` for every ingested record.
- Emits an `AuditEvent` (`HISTORICAL_IMPORT_COMMIT`) for institutional compliance.

---

## 3. Supported Historical Import Types

| Import Type | Primary Identifiers | Mandatory Fields | Optional / Derived Fields |
|---|---|---|---|
| **STUDENTS** | USN | USN, First Name, Program Code | Last Name, Scheme, Cohort, Section, Quota, Category, Email, Phone, Semester |
| **COURSES** | Course Code, Scheme | Code, Title, Department Code, Semester, Credits | Course Type, L-T-P Hours, CIE Max Marks, SEE Max Marks |
| **CO_PO_MAPPINGS** | Course, CO Code, PO Code | Course Code, CO Code, Statement, PO Code, Mapping Level | Bloom Level, Target %, PSO Code |
| **EXAM_RESULTS** | USN, Course Code, Semester | USN, Course Code, Semester, CIE Marks, SEE Marks | Grade, Result Status, Academic Year |
| **FACULTY_ASSIGNMENTS** | Employee ID, Course Code | Employee ID, Course Code, Semester | Faculty Name, Academic Year, Section, Is Primary |

---

## 4. Exceptional Manual Entry (Section 5.10 Compliance)

Under VTU regulations and NBA guidelines, certain exceptional historical records (such as lateral entry transfer orders, legacy sports quota exemptions, or discontinued course equivalents) cannot be batch imported.

The **Authorized Manual Historical Entry** interface (`/historical-import/manual-entry/`) enables authorized administrators to:
1. Select the entity type and enter the primary identifier.
2. Provide structured JSON attributes of the historical record.
3. Record mandatory institutional justification and audit rationale.
4. Require review and verification by academic administrators before final inclusion.

---

## 5. Security & Access Control

Server-side authorization is strictly enforced using `RoleRequiredMixin`:

| Role | View Batches | Upload & Dry-Run | Commit Batches | Download Errors | Provenance Audit | Manual Entry |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Super Administrator** | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; |
| **Principal / Management** | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; |
| **HOD / Dept Coordinator** | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; |
| **IQAC / NBA Coordinator** | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; |
| **Exam Cell** | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; | &#10003; |
| **External Auditor** | &#10003; | &times; | &times; | &#10003; | &#10003; | &times; |
| **Faculty / Student** | &times; | &times; | &times; | &times; | &times; | &times; |

---

## 6. Verification & Automated Testing

Seed synthetic historical data and demonstrate coexistence:
```powershell
.\.venv\Scripts\python.exe manage.py seed_phase7_data
```

Execute all automated unit and integration tests:
```powershell
.\.venv\Scripts\python.exe manage.py test apps.historical_import
```
