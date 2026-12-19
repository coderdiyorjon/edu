# Upgrade Report — `edu` Educational Lessons Portal

## 1. Executive Summary

The `edu` Django educational lessons portal has been audited, hardened, refactored, modernized, tested, and documented while preserving its domain model, Uzbek UI identity, existing SQLite dataset (`db.sqlite3`), uploaded materials (`media/`), and legacy URL compatibility.

**Key outcomes:**
- **Security hardened:** Removed hardcoded `SECRET_KEY`, added env-driven configuration with strict failure when `DJANGO_SECRET_KEY` is missing in production, restricted default `ALLOWED_HOSTS`, fixed `csrf_failure` to return HTTP `403`, hardened file downloads (path containment, `SuspiciousFileOperation` handling, safe filenames, MIME types, `nosniff`), and added upload extension/size validation.
- **Production static serving fixed:** Configured `STATIC_ROOT` and WhiteNoise (`CompressedManifestStaticFilesStorage`) so assets serve properly when `DEBUG=False`.
- **Search & filtering upgraded:** Fixed subject-name collisions with ID-based filtering (`?science_id=` / `?course_science_id=`, keeping `?science=` / `?course=` compatible), expanded search to cover lesson titles, subject names, class/course names, **and** cached PDF text content via `pymupdf`.
- **Performance improved:** Eliminated N+1 queries in `index()` via `prefetch_related`/`select_related` (verified at 6 queries total by `assertNumQueries(6)`) and cached PDF text extraction by `(path, mtime_ns, size)`.
- **UI/UX modernized:** Replaced the fixed `1175px` table stylesheet with a responsive, dark-mode-aware card layout, fixed template defects, added inline search, active sidebar states, filter chips, real file-type icons/extensions, and styled `404`/`500`/`csrf_failure` pages.
- **Quality & reproducibility added:** Pinned `requirements.txt` / `requirements-dev.txt`, `pyproject.toml` (Ruff), `.gitignore`, `.env.example`, `.gitattributes`, multi-stage `Dockerfile`, `compose.yaml`, GitHub Actions CI, `README.md`, and 20 automated tests — all passing.

## 2. Original Problems Discovered

1. Hardcoded `django-insecure-...` `SECRET_KEY` and `ALLOWED_HOSTS = ['*']` in `edu/settings.py`.
2. `DEBUG = False` with no `STATIC_ROOT` or WhiteNoise — static assets failed to load in production.
3. `download_pdf` lacked path-traversal checks, crashed with HTTP `500` on missing/empty files, and leaked directory prefixes in download filenames.
4. `csrf_failure` returned HTTP `200` instead of `403` with unstyled HTML.
5. No upload validation on `FileField` (arbitrary active/executable extensions allowed).
6. Existing `db.sqlite3` contains 2 school rows (IDs 9, 12) and 6 university rows (IDs 11–16) with mismatched `classes`/`course` vs `science` foreign keys (manual test data); no `clean()` validation existed.
7. Subject filtering collided on identical names across classes/courses (e.g., `Alifbe`).
8. Search only scanned PDF file contents, missed lesson titles/subjects, tried to open non-PDFs with PyMuPDF, and logged with `print()`.
9. N+1 SQL queries in `index()` and unused/duplicate imports in `courses/views.py`.
10. Hardcoded `width: 1175px` table layout broke mobile/tablet/laptop responsiveness and Dashmix dark mode; hardcoded `.pdf` suffix misrepresented `.doc`/`.docx`/`.pptx`/`.xlsx`/`.jpg`/`.gif` downloads; duplicate `id="css-main"` and other HTML defects.
11. Missing `requirements.txt`, `.gitignore`, `.env.example`, `README.md`, Dockerfile, tests, linting, and CI.
12. Deprecated `import fitz` API warning in PyMuPDF 1.28.

## 3. Changes Implemented

### Security & Configuration
- Refactored `edu/settings.py` with stdlib `.env` loading, environment-driven `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `LANGUAGE_CODE`, `TIME_ZONE`, `DB_PATH`, `MEDIA_ROOT`, `MAX_UPLOAD_SIZE_MB`, `LOG_LEVEL`, and HTTPS/cookie/HSTS flags.
- Raises `ImproperlyConfigured` if `DJANGO_SECRET_KEY` is unset when `DJANGO_DEBUG=False`.
- Configured `X_FRAME_OPTIONS = "DENY"`, `SECURE_CONTENT_TYPE_NOSNIFF = True`, `SECURE_REFERRER_POLICY = "same-origin"`, `SESSION_COOKIE_HTTPONLY = True`, `SameSite=Lax` cookies, WhiteNoise middleware, SQLite timeout (`20s`), and structured console logging.
- Updated `edu/urls.py` to use `django.conf.settings`, add `/healthz/`, and configure Uzbek Django Admin branding.
- Updated `csrf_failure` to log warnings and return HTTP `403` with styled `templates/csrf_failure.html`.

### Models, Validation & Admin
- Added `edu/uploads.py` (`ALLOWED_LESSON_EXTENSIONS`, `lesson_file_extension_validator`, `validate_lesson_file_size`, `LessonFileMixin`).
- Added non-destructive `clean()` checks, `FileExtensionValidator`, `Meta.ordering`, and Ruff/Django style ordering (`DJ012`) to `classes/models.py` and `courses/models.py`.
- Added metadata/validator-only migrations `classes/migrations/0006_...py` and `courses/migrations/0005_...py` (confirmed SQL `-- (no-op)` via `sqlmigrate`).
- Enhanced `classes/admin.py` and `courses/admin.py` with `list_filter`, `list_select_related`, `search_fields`, and `file_type` display column; removed commented-out dead code.

### Views, Search & Downloads
- Added `courses/services.py`:
  - `resolve_safe_media_path`: catches `OSError`/`ValueError`/`SuspiciousFileOperation`, enforces `MEDIA_ROOT` containment, checks `is_file()`.
  - `_extract_pdf_text_cached` (`@lru_cache(maxsize=256)` keyed by `(pdf_path, mtime_ns, file_size)` using `import pymupdf`).
  - `find_lesson_ids_matching_pdf_text`: skips non-PDFs and unreadable/missing files safely with structured logging.
  - `build_download_filename` and `guess_content_type`: preserves real extensions and MIME types.
- Refactored `courses/views.py`:
  - Added `@require_safe` `healthz` endpoint verifying DB connectivity (`SELECT 1`).
  - Eliminated N+1 queries with `Prefetch(..., to_attr="sciences")` and `select_related`.
  - Added collision-free `?science_id=` / `?course_science_id=` filtering while keeping `?science=` / `?course=` compatible.
  - Combined DB search (`lessonName`/`name`, `science`, `classes`/`course`) with PDF full-text search.
  - Hardened `download_pdf` with `@require_safe`, safe path resolution, `404` for empty/missing/unsafe files, proper `Content-Type`, and `X-Content-Type-Options: nosniff`.
- Cleaned unused import in `classes/views.py`.

### Frontend & UI/UX
- Rewrote `static/css/TableStyle.css` into a responsive, fluid, dark-mode-compatible stylesheet using Dashmix `.dark-mode` classes, hover highlights, word-wrapping for long lesson titles, pill badges, download buttons, and mobile breakpoints.
- Modernized `templates/index.html`:
  - Fixed `<html lang="uz">`, duplicate `id="css-main"`, trailing icon href space, `#` brand link, `pixelcave` author leftover, and `rel="noopener noreferrer"` on external links.
  - Added inline search bar, active sidebar highlighting, open submenu state, active filter chips, lesson counts, reset filter button, and conditional section display.
  - Replaced hardcoded `.pdf` suffix and `PDF` header with real file extension badges and file-type FontAwesome icons (`Fayl` column).
  - Improved accessibility (`aria-label`, `aria-hidden`, `scope="col"`, `role="search"`, semantic `<section>`/`<main>`).
- Styled `templates/csrf_failure.html` and added `templates/404.html` and `templates/500.html`.

### Dependencies, Docker, CI & Docs
- Created `.venv` (Python 3.13) and installed pinned compatible releases: `Django 5.2.20`, `PyMuPDF 1.28.2`, `whitenoise 6.12.0`, `gunicorn 23.0.0`, `ruff 0.17.8`.
- Created `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.gitignore`, `.gitattributes`, `.env.example`, `.dockerignore`, multi-stage `Dockerfile`, `compose.yaml`, `.github/workflows/ci.yml`, `README.md`, `UPGRADE_PLAN.md`, and `UPGRADE_REPORT.md`.

## 4. Files Created / Modified

**Modified (18):**
- `edu/settings.py`, `edu/urls.py`, `edu/asgi.py`, `edu/wsgi.py`, `manage.py`
- `classes/models.py`, `classes/admin.py`, `classes/views.py`, `classes/apps.py`, `classes/tests.py`
- `courses/models.py`, `courses/admin.py`, `courses/views.py`, `courses/apps.py`, `courses/tests.py`
- `static/css/TableStyle.css`, `templates/index.html`, `templates/csrf_failure.html`

**Created (19):**
- `edu/uploads.py`, `courses/services.py`
- `classes/migrations/0006_alter_classes_options_alter_lessonsschool_options_and_more.py`
- `courses/migrations/0005_alter_courses_options_alter_lessonsuni_options_and_more.py`
- `templates/404.html`, `templates/500.html`
- `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`
- `.gitignore`, `.gitattributes`, `.env.example`, `.dockerignore`, `Dockerfile`, `compose.yaml`
- `.github/workflows/ci.yml`, `README.md`, `UPGRADE_PLAN.md`, `UPGRADE_REPORT.md`

**Deleted:** None. Existing `db.sqlite3` and `media/` were preserved untouched.

## 5. Verification Results

| Check | Result | Notes |
| --- | --- | --- |
| `ruff check .` | Passed | All checks passed |
| `ruff format --check .` | Passed | 22 files formatted |
| `python manage.py check` | Passed | 0 issues |
| `python manage.py check --deploy` (HTTPS env vars) | Passed | 0 issues, 0 silenced |
| `python manage.py makemigrations --check --dry-run` | Passed | No changes detected |
| `sqlmigrate classes 0006` & `courses 0005` | Verified | Pure `-- (no-op)` SQL migrations |
| `python manage.py collectstatic --noinput --clear` | Passed | 153 copied, 427 post-processed |
| `python manage.py test -v 2` | Passed | 20 tests in 1.275s (OK) |
| Missing `DJANGO_SECRET_KEY` guard (`DEBUG=False`) | Verified | Raises `ImproperlyConfigured` |
| Read-only smoke test on real `db.sqlite3` & `media/` | Passed | `/`, `/healthz/`, WhiteNoise CSS, `?science_id=2`, PDF searches (`perimetri`, `tub son`), `.doc` & `.pdf` downloads, missing-file `404`, custom `404` page |
| Docker image build (`docker compose build`) | Not verified | Local Docker Desktop daemon (`dockerDesktopLinuxEngine`) was not running |

## 6. Security Audit Scope & Limitations

This audit inspected all repository Python code, templates, CSS, configuration, and database references, and verified fixes with unit/integration tests and Django deploy checks. It does **not** constitute a formal penetration test, infrastructure audit, or dependency CVE scan against a live vulnerability database. Production security still depends on proper HTTPS termination, secret rotation, server hardening, and restricted admin access.

## 7. Remaining Issues & Known Limitations

1. **Docker build unverified locally:** The Docker daemon was offline during this session; run `docker compose build` once Docker Desktop / Engine is started.
2. **Existing test/dummy rows in `db.sqlite3`:** 2 `LessonsSchool` rows (IDs 9, 12) and 6 `LessonsUni` rows (IDs 11–16) have mismatched class/course vs science FKs from earlier manual testing. Left untouched to avoid altering user data.
3. **Orphaned files in `media/` (5 files, left untouched):**
   - `media/pdfFilesSchool/1_-_modul_topshirigi_Python_dasturlash_tilidan_1.pdf`
   - `media/pdfFilesSchool/Data_Dictionary_-_carprices.xlsx`
   - `media/pdfFilesSchool/Twofish_Encryption_Algorithm_-_GeeksforGeeks.pdf`
   - `media/pdfFilesUniversity/1_-_modul_topshirigi_Python_dasturlash_tilidan.pdf`
   - `media/pdfFilesUniversity/Cast_blokli_shifrlash_algoritmi.pptx`
4. **Pending no-op migrations on `db.sqlite3`:** `db.sqlite3` was kept untouched to avoid binary diff churn; run `python manage.py migrate` to record `classes.0006` and `courses.0005`.
5. **Tracked `db.sqlite3`, `media/`, and `.idea/`:** Already tracked in Git history. `.gitignore` now ignores `.idea/` for new files; consider untrack/externalize `db.sqlite3` and `media/` before public or multi-environment deployment.

## 8. Recommended Future Improvements

- Clean up the 8 mismatched test rows and 5 orphaned `media/` files via Django Admin after review.
- Add pagination if lesson counts grow beyond a few hundred entries.
- Store extracted PDF text in a database column (or SQLite FTS5) if the PDF library grows large enough that on-demand first-search indexing becomes slow.
- Add automated dependency vulnerability scanning (e.g., `pip-audit` or Dependabot) in GitHub Actions.
- Migrate runtime database and media storage to persistent backed-up volumes outside Git.
