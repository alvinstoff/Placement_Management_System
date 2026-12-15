# Placement Management System

A Django website that runs a college's campus placements from one place. Faculty post job drives and manage applicants. Students check whether they qualify, apply with an uploaded resume and follow each result.

**Roles:** Student and Faculty (Admin)

**Live website:** _add your public address here after deploying_

## Purpose

Placement work is usually spread over notice boards, spreadsheets and email. This system keeps companies, drives, student records, documents and results together, and shows each person only what they are allowed to see.

## Run it in VS Code

You need [Python 3.10 to 3.14](https://www.python.org/downloads/) (on Windows, tick **Add python.exe to PATH** while installing) and [VS Code](https://code.visualstudio.com/).

1. Extract the zip. In VS Code choose **File > Open Folder** and pick `Placement_Management_System`, the folder that contains `manage.py`.
2. If VS Code asks, trust the folder and install the recommended **Python** extensions.
3. Press **F5**.

The first run creates a virtual environment, installs the packages and prepares the database. This needs internet and takes about a minute. The website then opens at http://127.0.0.1:8000/. To stop it, press **Shift+F5**.

Sign-in details for the sample accounts are in `DEMO_CREDENTIALS.txt`, which is created on your computer and never pushed to GitHub.

### Or type the commands

In VS Code choose **Terminal > New Terminal**.

Windows:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver
```

Mac or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py runserver
```

### If something goes wrong

| What you see | What to do |
|---|---|
| `python` is not recognised | Install Python again with **Add python.exe to PATH** ticked, then restart VS Code |
| F5 asks which debugger to use | Open the folder that contains `manage.py`, not the folder above it |
| That port is already in use | Stop the other server, or run `manage.py runserver 8001` |
| The page has no colours | `.env` is missing. Copy `.env.example` to `.env` |
| You want to start over | **Terminal > Run Task > Start again with fresh sample data** |

## Key features

| Student | Faculty (Admin) |
|---|---|
| Register, sign in, edit profile and photo | See placement figures by stage and branch |
| Search drives and see which ones they qualify for | Add, edit and delete companies, drives and notices |
| Apply, edit or withdraw before the last day | Search students, verify marks, close accounts |
| Upload, replace and delete documents | Open and check documents, with a remark |
| Follow each application on a progress line | Shortlist many at once, set interviews, upload offer letters |
| Open their own offer letter | Download filtered applications as CSV, end any session |

- **Document uploads:** PDF or Word, up to 5 MB. The contents are checked, not only the name. Files are private to the owner and faculty.
- **Image uploads:** profile photos, company logos and notice pictures, with a preview before saving. Images are resized on the server.
- **Sessions:** sign-out after 30 minutes without activity, or 7 days with "Keep me signed in". Recently opened drives are remembered.
- **Cookies:** session key, form protection, light or dark theme, last login type used, cookie note.
- **Live pages:** dashboards and application status update by themselves within about five seconds.

## Where each requirement is met

| Requirement | Where to look |
|---|---|
| Home page and navigation | `placements/templates/placements/home.html`, `templates/includes/header.html`, dashboards in `placements/views.py` |
| Project structure, two or more apps | `accounts`, `documents`, `placements`, each with its own `urls.py` |
| User authentication | `accounts/views.py`: `register`, `login_view`, `logout_view` |
| Role-based access | `accounts/permissions.py`: `student_only`, `faculty_only` |
| Database and models | `models.py` in each app; SQLite in `config/settings.py` |
| Data entry forms and validation | `forms.py` in each app, `documents/files.py` for uploads |
| CRUD operations | `drive_add`, `drive_list`, `drive_edit`, `drive_delete` in `placements/views.py`; the same for companies, notices, applications and documents |
| Template inheritance | `templates/base.html`, extended by every page; shared pieces in `templates/includes/` |
| Search and filtering | `drive_list`, `application_list`, `student_list`, `company_list`, `document_list`, `notice_list` |
| Frontend design | `static/css/style.css`, `static/js/main.js` |
| Security and access denial | `accounts/permissions.py`, `templates/403.html`, `own_document` and `allowed_application` |
| Deployment | `DEPLOYMENT.md` |

## Database

```
User 1--1 StudentProfile *--1 Branch *--* Drive *--1 Company
User 1--* Document
StudentProfile 1--* Application *--1 Drive
Application *--1 Document (the resume)
Application 1--* ApplicationEvent (history)
User 1--* Notice
```

A student can apply to a drive only once, which the database enforces. Companies with drives, drives with applications and resumes in use are protected from deletion.

## Project structure

```
Placement_Management_System/
  manage.py
  requirements.txt
  .env.example          copy to .env for settings that differ per computer
  .vscode/              F5 run settings and tasks
  scripts/prepare.py    first-run set-up used by VS Code
  config/               settings and main URLs
  accounts/             users, roles, login, sessions, students
  documents/            private uploads and file checks
  placements/           companies, drives, applications, notices
  templates/            base page, error pages, shared pieces
  static/               CSS, JavaScript, font
  docs/screenshots/     main pages and operations
```

`db.sqlite3` (the database) and `uploads/` (files people add) are in the project folder but are not pushed to GitHub, because they hold personal data.

## Tests

**Terminal > Run Task > Run tests**, or `python manage.py test`. They cover sign-in, roles, blocked addresses, CRUD, uploads, filters and sessions.

## Screenshots

| | |
|---|---|
| ![Home](docs/screenshots/01-home.png) Home | ![Login](docs/screenshots/02-login.png) Login |
| ![Student dashboard](docs/screenshots/04-student-dashboard.png) Student dashboard | ![Faculty dashboard](docs/screenshots/11-faculty-dashboard.png) Faculty dashboard |
| ![Drives](docs/screenshots/05-drives.png) Search and filter | ![Eligibility](docs/screenshots/06-eligibility.png) Eligibility check |
| ![Upload](docs/screenshots/07-upload-document.png) Document upload | ![Image preview](docs/screenshots/09-image-preview.png) Image upload with preview |
| ![Applicants](docs/screenshots/18-drive-applicants.png) Applicants | ![Access denied](docs/screenshots/20-access-denied.png) Access denied |

More are in `docs/screenshots/`.

## Notes

The sample companies, students and figures are invented. The typeface is Archivo (licence in `static/fonts`).
