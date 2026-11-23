# NBA Accreditation, OBE Configuration & SAR Reporting Guide

## 1. Overview & Regulatory Purpose

The **NBA Accreditation & IQAC Management Module (`apps.nba`)** provides an end-to-end institutional workflow for managing accreditation cycles, monitoring evidence readiness across all 10 NBA criteria, generating verified Self-Assessment Report (SAR) drafts (specifically **Criterion 3: Course Outcomes and Program Outcomes**), and facilitating authorized human peer-review sign-offs.

It strictly adheres to:
1. **NBA Tier-I & Tier-II Undergraduate Engineering Manuals**: Official 10-criteria evaluation framework, weightage distributions, and reporting formats.
2. **VTU Regulations & Outcome-Based Education (OBE) Guidelines**: Dual framework coexistence (11-PO for 2025 onwards, 12-PO for pre-2025 schemes).
3. **Zero Fake Metrics Rule**: Data gaps, unmapped outcomes, or missing examination marks are explicitly surfaced as diagnostic warnings; numbers and attainment levels are never fabricated.

---

## 2. 11-PO / 12-PO Coexistence in NBA Reporting

The system enforces strict framework separation across all SAR calculations, matrices, and export tables:

| Parameter | Pre-2025 Schemes (e.g. 2022 Scheme) | 2025 Scheme Onwards (New Regulations) |
| :--- | :--- | :--- |
| **Active Framework** | 12 Program Outcomes (`12_PO`) | 11 Program Outcomes (`11_PO`) |
| **Outcome Range** | PO1 through PO12 (includes Life-long Learning) | PO1 through PO11 strictly |
| **PO12 Availability** | Fully available, mapped, and computed | **Prohibited**: Never emitted in headers, tables, or JSON |
| **Synthetic PO12** | N/A | **Zero Tolerance**: Creating PO12 raises validation error |
| **SAR Table B.3.1.3** | 12 PO columns + PSOs | 11 PO columns + PSOs (PO12 omitted) |
| **SAR Table B.3.3.2** | 12 PO columns + PSOs | 11 PO columns + PSOs (PO12 omitted) |

---

## 3. Official 10 NBA Criteria Structure

The application models the standard 10 criteria for Tier-II (Affiliated Colleges, 1000 Total Marks) and Tier-I (Autonomous Institutions, 1000 Total Marks):

| Criterion | Criterion Title | Tier-II Marks | Tier-I Marks | Core Responsibility |
| :---: | :--- | :---: | :---: | :--- |
| **1** | Vision, Mission and Program Educational Objectives | 50 | 60 | Department Vision/Mission alignment, PEO formulation & review |
| **2** | Program Curriculum and Teaching-Learning Processes | 100 | 120 | Course delivery, syllabus coverage, ICT tools, lab adequacy |
| **3** | **Course Outcomes and Program Outcomes** | **120** | **175** | **CO statements, Bloom levels, CO-PO articulation, attainment** |
| **4** | Students' Performance | 150 | 100 | Enrollment ratios, success rate without backlogs, placements |
| **5** | Faculty Information and Contributions | 200 | 150 | SFR (&le; 1:20), Cadre ratio (1:2:6), faculty retention, FDPs |
| **6** | Facilities and Technical Support | 80 | 80 | Classrooms, hardware/software labs, Wi-Fi, safety measures |
| **7** | Continuous Improvement | 50 | 75 | Action taken on attainment gaps, PO attainment improvements |
| **8** | First Year Academics | 50 | 50 | Basic sciences faculty, 1st year academic performance |
| **9** | Student Support Systems | 50 | 50 | Mentoring system, professional chapters, grievance redressal |
| **10** | Governance, Institutional Support & Finance | 120 | 120 | Budget allocation/utilization, BOG minutes, library resources |

---

## 4. Evidence Readiness Engine (`readiness_engine.py`)

Evidence readiness is tracked via discrete `EvidenceReadinessItem` checklist checkpoints linked to sub-criteria:
- **Status Lifecycle**: `MISSING` &rarr; `IN_PROGRESS` &rarr; `SUBMITTED` &rarr; `VERIFIED` (or `REVISION_REQUESTED`).
- **Readiness Formula**:
  $$\text{Criterion Readiness \%} = \left( \frac{\text{Verified Items}}{\text{Total Required Checkpoints}} \right) \times 100$$
- **Color Coding**:
  - **Green (&ge; 80%)**: High readiness; evidence verified and compliant.
  - **Amber (50% - 79%)**: Moderate readiness; documents submitted or in progress.
  - **Red (< 50%)**: Critical deficiency; missing mandatory evidence folders.

---

## 5. SAR Criterion 3 Report Engine (`sar_engine.py`)

The SAR Engine compiles official, audit-ready NBA Criterion 3 tables:

### Table B.3.1.1: Course Outcomes (COs)
- Lists measurable Course Outcomes for courses in the regulation scheme.
- Captures Revised Bloom's Taxonomy cognitive levels (L1 Remember to L6 Create).
- Displays target threshold score percentage (default 60%) and NBA rubric target level (2.5 / 3.0).

### Table B.3.1.2: Articulation Matrix with Pedagogical Justifications
- Articulation matrix mapping each CO to POs and PSOs.
- Correlation levels: **1** (Low/Slight), **2** (Medium/Moderate), **3** (High/Substantial).
- Enforces mandatory pedagogical justification explaining how lectures, assignments, and labs achieve the target attribute.

### Table B.3.1.3: Program-Level Articulation Matrix (All Courses across Curriculum)
- Master matrix compiling every course in the curriculum against all program outcomes.
- For 12-PO schemes: Headers `PO1`..`PO12`, `PSO1`..`PSO3`.
- For 11-PO schemes: Headers `PO1`..`PO11`, `PSO1`..`PSO3`. Zero `PO12` column emitted.
- Computes column-wise average program articulation score.

### Table B.3.2.2: Course Outcomes Attainment Record
- Summarizes performance for all course offerings in the Current Academic Year (CAY).
- Displays Average CO Attainment score, Target Benchmark (2.50), and Attainment Met status (`Attained` vs `Target Gap` vs `Missing Run`).

### Table B.3.3.2: Program Outcomes and PSOs Attainment Matrix
- Direct PO Attainment: Weighted average across all courses mapped to each outcome:
  $$\text{PO}_j^{\text{Direct}} = \frac{\sum_i (\text{CO}_i \times \text{Mapping}_{ij})}{\sum_i \text{Mapping}_{ij}}$$
- Indirect PO Attainment: Exit surveys and employer/alumni feedback (20% weight).
- Overall PO Attainment:
  $$\text{PO}_j^{\text{Overall}} = (0.80 \times \text{PO}_j^{\text{Direct}}) + (0.20 \times \text{PO}_j^{\text{Indirect}})$$
- Attainment Gap:
  $$\text{Gap}_j = \text{Target Benchmark (2.50)} - \text{PO}_j^{\text{Overall}}$$

---

## 6. Versioned SAR Snapshots & Immutability Locking

To ensure regulatory compliance and reproducibility:
- Every SAR draft generation creates a `SARDraftSnapshot` with a monotonically increasing version number (`v1`, `v2`, ...).
- **Freezing Mechanism**:
  - Once authorized by the Principal or IQAC Head, `snapshot.freeze(user)` permanently locks the record (`is_locked=True`, status `FROZEN_LOCKED`).
  - Attempting to mutate a locked snapshot raises a `ValidationError`.
  - Recalculations or revisions must create a new version (`v2`), preserving historical audit records.

---

## 7. Multi-Stage Human Peer-Review Workflow

Reports require formal human evaluation before submission:
1. **DRAFT**: Prepared by Program / Criterion In-Charge.
2. **SUBMITTED_TO_HOD**: Submitted for departmental scrutiny.
3. **HOD_APPROVED (`ENDORSE`)**: Endorsed by Department Head.
4. **IQAC_APPROVED (`APPROVE`)**: Formally reviewed by the College IQAC Committee.
5. **FROZEN_LOCKED (`FREEZE`)**: Approved and locked by the Principal for NBA upload.
- Any reviewer may issue `REQUEST_CHANGES` with mandatory revision critique notes, resetting the draft for corrective editing.

---

## 8. Exporting & Print Support

- **Print / PDF Layout**: Styled with `@media print` CSS for official institutional printing and PDF export. Automatically hides navigation bars, action buttons, and diagnostic banners.
- **CSV Data Exports**:
  - `/nba/sar/<id>/export/table_3_1_3/`: Program Articulation Matrix CSV.
  - `/nba/sar/<id>/export/table_3_2_2/`: Course Attainment Records CSV.
  - `/nba/sar/<id>/export/table_3_3_2/`: Program PO/PSO Attainment Matrix CSV.
  - `/nba/sar/<id>/export/warnings/`: Missing Data Diagnostic Warnings CSV.

---

## 9. Quick Verification Commands

```powershell
# 1. Apply database migrations
.\.venv\Scripts\python.exe manage.py migrate

# 2. Seed official criteria, cycles, readiness checklists, and sample SAR drafts
.\.venv\Scripts\python.exe manage.py seed_phase8_data

# 3. Execute NBA automated test suite (8 tests)
.\.venv\Scripts\python.exe manage.py test apps.nba

# 4. Execute complete ERP regression test suite (97 tests)
.\.venv\Scripts\python.exe manage.py test
```
