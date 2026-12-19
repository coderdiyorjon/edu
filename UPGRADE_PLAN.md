# Upgrade Plan — `edu` Educational Lessons Portal

## 1. Current Project Overview

**`edu`** is a lightweight Django web portal built for organizing and sharing educational lesson materials (Uzbek language UI; footer references `student.jbnuu.uz`, Jizzakh Branch of National University of Uzbekistan).

It manages lessons across two distinct educational tracks:
- **School (`classes` app):** `Classes` (`1-Sinf`–`4-Sinf`) → `SciencesSchool` (subjects) → `LessonsSchool` (topic name, duration in hours, downloadable file).
- **University (`courses` app):** `Courses` (`1-kurs`–`4-kurs`) → `SciencesUni` (subjects) → `LessonsUni` (topic name, duration in hours, downloadable file).

**Intended users:**
- **Students:** Browse school classes and university courses via sidebar navigation, filter lessons by subject, search across lessons (including full-text search inside uploaded PDFs via PyMuPDF), and download attached files.
- **Instructor / Administrator:** Upload and manage classes, courses, subjects, and lesson files via Django Admin (`/admin/`).

## 2. Detected Technology Stack

| Component | Detected | Notes |
| --- | --- | --- |
| Language | Python (IDE metadata: 3.12) | Local machine has Python 3.11, 3.13, 3.15 |
| Web Framework | Django 5.1.2 | Initial project generated with 5.1.2; later migrations generated with 4.2 |
| PDF Text Extraction | PyMuPDF (`fitz`) | Imported in `courses/views.py` |
| Database | SQLite (`db.sqlite3`) | Committed with real sample data (11 school lessons, 16 uni lessons) |
| Frontend | Django Templates + Dashmix (Bootstrap 5) | Local static assets (`dashmix.min.css`, `dashmix.app.min.js`, Inter, FontAwesome, Simple-Line-Icons) |
| Deployment / Packaging | None | Missing `requirements.txt`, `pyproject.toml`, `.env.example`, `.gitignore`, `Dockerfile`, `README.md`, CI |
| Testing / Linting | None | `classes/tests.py` and `courses/tests.py` are empty stubs |

## 3. Existing Architecture Assessment

- Two domain apps (`classes`, `courses`) with shared presentation and download logic placed inside `courses/views.py`.
- **Preserved intentionally:** Keeping the two-app split (`classes` vs `courses`) and existing database table/column names avoids risky schema renames and preserves existing migrations and `db.sqlite3` data.
- **Not adding unnecessary infrastructure:** No microservices, PostgreSQL requirement, Redis, Celery, Elasticsearch, or React SPA rewrite — the project is a small, read-heavy educational portal with ~27 lessons. SQLite with safe concurrency settings, WhiteNoise for static files, Gunicorn for WSGI serving, and a lightweight mtime-keyed in-memory PDF text cache fit the actual scale cleanly.
- **Docker evaluation:** Beneficial here because the repo has no dependency manifest or virtualenv, uses a native C/C++ dependency (PyMuPDF), and deploys as a web app with `DEBUG=False` and static/media serving. Providing `Dockerfile`, `.dockerignore`, and `compose.yaml` ensures reproducible setup and deployment without relying on a developer's local `venv`.

## 4. Identified Issues

### Critical (Security, Broken Functionality, Data Integrity)
1. **Hardcoded `SECRET_KEY` in `edu/settings.py`** (`django-insecure-...`) committed to source control.
2. **Broken production static/host configuration:** `DEBUG = False` with `ALLOWED_HOSTS = ['*']`, no `STATIC_ROOT`, and no WhiteNoise — all CSS, JS, fonts, and favicons 404 when served with `DEBUG = False`.
3. **Unsafe/fragile `download_pdf` view (`courses/views.py`):**
   - No path containment validation against `MEDIA_ROOT`.
   - Unhandled `ValueError` (HTTP 500) when `lesson.pdfFile` is empty/null.
   - Unhandled `FileNotFoundError` (HTTP 500) when the file is missing on disk.
   - Uses `lesson.pdfFile.name` (includes directory prefix like `pdfFilesSchool/...`) as download filename instead of `os.path.basename`.
   - Unsanitized download display and hardcoded `.pdf` extension in `templates/index.html` even for `.doc`, `.docx`, `.pptx`, `.xlsx`, `.jpg`, `.gif` files.
4. **`csrf_failure` view returns HTTP 200 instead of 403**, exposes raw `reason` without proper HTML structure/styling.
5. **Missing production security settings** (env-driven `CSRF_TRUSTED_ORIGINS`, secure cookie/HSTS flags, `X_CONTENT_TYPE_OPTIONS`, `REFERRER_POLICY`, `X_FRAME_OPTIONS`).
6. **No upload file validation:** `FileField` accepts arbitrary executable or active-content uploads (`.html`, `.svg`, `.js`, `.exe`, `.py`, etc.). Must add `FileExtensionValidator` allowing safe educational document/media types (including all types currently present in `media/`).
7. **Database consistency gaps (verified read-only against `db.sqlite3`):**
   - 2 `LessonsSchool` rows (IDs 9, 12) and 6 `LessonsUni` rows (IDs 11–16) have mismatched `classes`/`course` vs `science.classes`/`science.course` foreign keys (manual test entries).
   - No `clean()` validation prevents future mismatches.
   - Note: Existing rows will **not** be deleted or altered automatically.

### High (Architecture, Performance, Key Bugs)
8. **Subject filter collision bug:** Filtering uses `?science=<name>` or `?course=<name>` without scoping by class/course ID, and sidebar links are not URL-encoded. Duplicate subject names across classes/courses (e.g., `Alifbe`) collide.
9. **Incomplete & slow search:** `qidirish_pdfs()` only searches inside PDF text and completely ignores lesson titles, subject names, and class/course names. It also tries to open non-PDF files (`.doc`, `.docx`, `.gif`, `.jpg`, `.xlsx`) with PyMuPDF and prints errors via `print()` instead of structured logging.
10. **N+1 database queries in `index()`:** `SciencesSchool.objects.all()` and `SciencesUni.objects.all()` are queried twice each without `select_related`, and lessons are queried without `select_related`.
11. **Missing dependency management & reproducible runtime:** No `requirements.txt`, `pyproject.toml`, `.env.example`, or `.gitignore`.
12. **Zero automated tests** covering views, filtering, search, PDF extraction, download error paths, model validation, CSRF handling, and security headers.

### Medium (UI/UX, Maintainability, Code Quality)
13. **Broken responsive layout & dark mode:** `static/css/TableStyle.css` uses hardcoded `width: 1175px` and light-only colors, overflowing laptops/tablets/mobiles and breaking Dashmix dark mode. Long unbroken lesson titles overflow table cells.
14. **Template defects (`templates/index.html`):**
    - Duplicate `id="css-main"` on two `<link>` tags.
    - Trailing whitespace in `apple-touch-icon` href.
    - Brand logo links to `#` instead of `{% url 'index' %}`.
    - Hardcoded `.pdf` suffix on download links regardless of real file extension.
    - External `target="_blank"` links missing `rel="noopener noreferrer"`.
    - `meta name="author" content="pixelcave"` template leftover.
    - Unconditional display of both tables even when filtering one track (shows irrelevant empty table).
    - Missing active sidebar highlight, breadcrumbs/filter context chip, clear-filter button, lesson count summary, file type icons/badges, and consistent inline-style cleanup.
    - Unpolished `templates/csrf_failure.html` missing doctype, charset, viewport, and styles.
15. **Code quality issues in `courses/views.py`:**
    - Unused `import re`.
    - Duplicate import statements at lines 40–42.
    - `from edu import settings` instead of `from django.conf import settings` in `edu/urls.py`.
    - `print()` instead of `logging.getLogger(__name__)`.
    - Sidebar query/grouping logic uses `zip()` + nested template loops instead of `prefetch_related` directly on `Classes`/`Courses`.
16. **Admin ergonomics:** Missing `list_filter`, `list_select_related`, file download status column, and clean validation feedback.

### Low (Developer Experience, Hygiene, Optional Observations)
17. **Orphaned media files (documented only — NOT deleted):**
    - `media/pdfFilesSchool/1_-_modul_topshirigi_Python_dasturlash_tilidan_1.pdf`
    - `media/pdfFilesSchool/Data_Dictionary_-_carprices.xlsx`
    - `media/pdfFilesSchool/Twofish_Encryption_Algorithm_-_GeeksforGeeks.pdf`
    - `media/pdfFilesUniversity/1_-_modul_topshirigi_Python_dasturlash_tilidan.pdf`
    - `media/pdfFilesUniversity/Cast_blokli_shifrlash_algoritmi.pptx`
18. **Missing documentation, formatting/linting config, and CI workflow.**
19. **IDE files (`.idea/`) tracked in Git** (will add `.idea/` to `.gitignore`, without deleting user's existing local files).

## 5. Prioritized Implementation Tasks

1. **Dependencies & Environment (Critical/High)**
   - Create `requirements.txt`, `requirements-dev.txt`, `pyproject.toml` (Ruff + pytest config), `.gitignore`, `.env.example`, and local `.venv` (Python 3.13) with Django 5.2 LTS, PyMuPDF, WhiteNoise, Gunicorn.
2. **Settings, Security & Logging (Critical)**
   - Refactor `edu/settings.py` to read `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `TIME_ZONE`, `LANGUAGE_CODE`, and HTTPS security flags from environment variables with safe defaults.
   - Configure `STATIC_ROOT`, WhiteNoise `CompressedManifestStaticFilesStorage`, structured logging, upload size limit, and `django.conf.settings` in `edu/urls.py`.
   - Fix `csrf_failure` to return HTTP `403` with a clean styled template.
   - Add a lightweight `/healthz/` endpoint for container/uptime health checks.
3. **Models & Admin Hardening (Critical/Medium)**
   - Add `FileExtensionValidator` (preserving all existing uploaded file types) and non-destructive `clean()` validation ensuring `science` belongs to the selected `classes`/`course`.
   - Add clean helper properties (`filename`, `file_extension`, `is_pdf`, `file_size`) and `ordering` metadata.
   - Enhance Django Admin (`list_filter`, `list_select_related`, file link/extension display, remove commented-out dead code).
   - Generate clean, non-destructive Django migrations (if needed for validators/ordering).
4. **Views, Search & Download Hardening (Critical/High)**
   - Extract PDF text extraction & mtime-keyed cache helper (`courses/services.py`).
   - Support searching across lesson name, subject name, class/course name, AND PDF text content (strictly skipping non-PDF files).
   - Fix subject filtering to support both `science_id` / `course_science_id` (precise, collision-free) and legacy `?science=<name>` / `?course=<name>` query parameters for backward compatibility.
   - Eliminate N+1 queries using `prefetch_related` and `select_related`.
   - Harden `download_pdf` with `MEDIA_ROOT` containment check, missing/empty file handling (404), safe basename filename, proper MIME type via `mimetypes`, and `X-Content-Type-Options: nosniff`.
   - Clean up unused/duplicate imports and replace `print()` with `logger`.
5. **Frontend & UI/UX Modernization (Medium)**
   - Rewrite `static/css/TableStyle.css` into a responsive, dark-mode-aware stylesheet integrated with Dashmix/Bootstrap 5 CSS variables.
   - Modernize `templates/index.html`: fix HTML defects, URL-encode query links, show accurate file extensions & icons, add clear filter/search header with lesson counts and reset link, highlight active subject in sidebar, hide irrelevant table when filtering a single track, handle long titles gracefully, add `rel="noopener noreferrer"`, improve accessibility (`aria-label`, semantic landmarks, keyboard focus, screen-reader text), preserve Uzbek/domain identity.
   - Style `templates/csrf_failure.html` consistently and add clean `templates/404.html` and `templates/500.html` error pages.
   - Keep zero external CDN dependencies (offline/intranet friendly).
6. **Dockerization (High)**
   - Create multi-stage `Dockerfile` (Python 3.12-slim, non-root user, `collectstatic`, healthcheck, Gunicorn), `.dockerignore`, and `compose.yaml` (persistent volumes for `db.sqlite3` data dir & `media/`, `.env` wiring, healthcheck).
   - Note: Local Docker daemon check failed (`dockerDesktopLinuxEngine` not running), so Docker image build validation will be flagged clearly if daemon remains unavailable.
7. **Testing, CI & Documentation (High/Medium)**
   - Write comprehensive tests in `classes/tests.py` and `courses/tests.py` (models, validation, admin, index view, filtering, legacy query params, search across titles/subjects/PDFs, PDF cache, download security & edge cases, CSRF 403, health check, static assets).
   - Add `.github/workflows/ci.yml` (Ruff, Django check, migration check, tests).
   - Write clear, accurate `README.md`.
8. **Verification & Final Report**
   - Run Ruff, `manage.py check`, `manage.py check --deploy` (with production env vars), `makemigrations --check`, `collectstatic`, full test suite, and live HTTP smoke test.
   - Inspect `git status` and `git diff`.
   - Write `UPGRADE_REPORT.md` accurately summarizing completed, verified, and unverified/remaining items.
