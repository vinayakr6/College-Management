# Notices, Service Requests & In-App Notifications (`apps.notifications`)

**Phase 9 — Module 5** implements audience-targeted institutional circulars, formal multi-stage service request & approval workflows, and recipient-isolated in-app notifications per Section 5.14 of `docs/COLLEGE_ERP_PROJECT_REFERENCE.md`.

---

## 1. Domain Architecture & Workflows

| Model | Purpose | Business & Security Rules |
| :--- | :--- | :--- |
| `Notice` | Targeted circulars scoped by role, department, program, or cohort | Drafts visible only to authors/admins; publishing (`publish_and_notify`) atomically creates `InAppNotification` rows for targeted recipients |
| `ServiceRequest` & `RequestActionLog` | Bonafide certificates, internship NOCs, duty leaves, transcripts, lab access | Tracks `SUBMITTED` → `UNDER_REVIEW` → `HOD_ENDORSED` → `APPROVED`/`REJECTED`; rejecting requires mandatory `decision_remarks`; every transition writes `RequestActionLog` and notifies requester |
| `InAppNotification` | Live user notification inbox (`unread_notifications` context processor) | Strictly recipient-isolated (`403 Forbidden` if another user attempts to read/mark read) |

---

## 2. Server-Side Permissions

- **Notices**: `STUDENT` users can view only published notices matching their role (`ALL` or `STUDENTS_ONLY`) and department/program/cohort (`403 Forbidden` on `FACULTY_STAFF_ONLY`, `HOD_ADMIN_ONLY`, or other departments' targeted circulars). Creating/publishing notices is restricted to staff/publishers.
- **Service Requests**: Requesters see and can cancel only their own requests (`403 Forbidden` for unrelated students); reviewers (`SUPER_ADMIN`, `PRINCIPAL`, `HOD`, `IQAC_NBA`, `FACULTY`, `EXAM_CELL`) process approvals/rejections and can export CSV ledgers.

---

## 3. Commands

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations notifications
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_notifications_data
.\.venv\Scripts\python.exe manage.py test apps.notifications
```
