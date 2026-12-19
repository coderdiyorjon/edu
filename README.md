# Darslar Portali (`edu`)

A lightweight Django web portal for organizing and sharing educational lessons across **School Classes** (`1-Sinf`–`4-Sinf`) and **University Courses** (`1-kurs`–`4-kurs`). Students can browse subjects, search across lesson titles, subjects, and **PDF text contents**, and download attached teaching materials.

## Main Features

- **Two educational tracks:** School classes (`classes` app) and university courses (`courses` app) with subjects and lessons.
- **Combined search:** Searches lesson topics, subject names, class/course names, and text inside attached `.pdf` files via PyMuPDF (with mtime/size-keyed in-memory caching).
- **Collision-free filtering:** Sidebar navigation filters by subject ID (`?science_id=` / `?course_science_id=`), while retaining backward compatibility for legacy `?science=` / `?course=` URLs.
- **Safe file downloads:** Validates file paths stay inside `MEDIA_ROOT`, preserves the actual file extension (`.pdf`, `.doc`, `.docx`, `.pptx`, `.xlsx`, `.jpg`, `.gif`, etc.), sets MIME types, and sends `X-Content-Type-Options: nosniff`.
- **Responsive UI with Dark Mode:** Built on the locally bundled Dashmix (Bootstrap 5) theme with no external CDN requirements.
- **Admin management:** Enhanced Django Admin (`/admin/`) with filters, `select_related` optimization, file-type indicators, upload validation, and consistency checks between lessons and subjects.
- **Health endpoint:** `GET /healthz/` returns `200 {"status": "ok"}` when the database is reachable.

## Technology Stack

- **Backend:** Python 3.11–3.13 (Docker uses 3.12), Django 5.2 LTS
- **PDF Extraction:** PyMuPDF (`pymupdf`)
- **Static Files:** WhiteNoise (`CompressedManifestStaticFilesStorage` when `DEBUG=False`)
- **WSGI Server:** Gunicorn
- **Database:** SQLite (`db.sqlite3`)
- **Frontend:** Django Templates + Dashmix (Bootstrap 5, FontAwesome, Inter)

## Architecture Overview

```text
edu/
├── classes/          # School track: Classes, SciencesSchool, LessonsSchool, Admin, Tests
├── courses/          # University track + shared portal views, PDF search & download services
│   ├── services.py   # Safe media path validation, cached PDF text search, MIME/filename helpers
│   └── views.py      # index, download_pdf, healthz, csrf_failure
├── edu/
│   ├── settings.py   # Environment-driven config, WhiteNoise, logging, security headers
│   ├── uploads.py    # Shared upload extension/size validators and file metadata mixin
│   └── urls.py       # Root routing
├── static/           # Bundled Dashmix assets + responsive TableStyle.css
├── templates/        # index.html, csrf_failure.html, 404.html, 500.html
├── media/            # Uploaded lesson files (school & university subdirectories)
├── Dockerfile
└── compose.yaml
```

## Prerequisites

- Python 3.11, 3.12, or 3.13
- `pip` and `venv`
- Docker & Docker Compose (optional, for containerized deployment)

## Local Installation & Setup

1. **Create and activate a virtual environment:**

   ```powershell
   # Windows PowerShell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   ```bash
   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements-dev.txt
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   ```

   Generate a secret key and set `DJANGO_SECRET_KEY` in `.env`:

   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   For local development, set `DJANGO_DEBUG=True` in `.env`.

4. **Apply metadata migrations and collect static files:**

   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   ```

   *(Optional)* Create a new superuser if needed:

   ```bash
   python manage.py createsuperuser
   ```

5. **Run locally:**

   ```bash
   python manage.py runserver
   ```

   Visit `http://127.0.0.1:8000/` for the student portal and `http://127.0.0.1:8000/admin/` for administration.

## Running with Docker

1. Copy `.env.example` to `.env`, set a strong `DJANGO_SECRET_KEY`, and set `DJANGO_ALLOWED_HOSTS` (e.g., `localhost,127.0.0.1`).
2. Prepare the persistent data directory and copy your existing SQLite database into it:

   ```bash
   mkdir -p data
   cp db.sqlite3 data/db.sqlite3
   ```

3. Build and start the container:

   ```bash
   docker compose up --build -d
   ```

4. Apply migrations inside the container (first run or after upgrades):

   ```bash
   docker compose exec web python manage.py migrate
   ```

5. Verify health:

   ```bash
   curl http://127.0.0.1:8000/healthz/
   ```

## Environment Variables

See `.env.example` for all supported variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | *(required when `DEBUG=False`)* | Cryptographic signing key |
| `DJANGO_DEBUG` | `False` | Enable debug mode (local dev only) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated allowed hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | *(empty)* | Comma-separated trusted origins (e.g. `https://edu.example.uz`) |
| `DJANGO_LANGUAGE_CODE` | `en-us` | Django language code (`uz` in `.env.example`) |
| `DJANGO_TIME_ZONE` | `UTC` | Time zone (`Asia/Tashkent` in `.env.example`) |
| `DJANGO_DB_PATH` | `db.sqlite3` | Path to SQLite database file |
| `DJANGO_MEDIA_ROOT` | `media/` | Directory storing uploaded lesson files |
| `DJANGO_MAX_UPLOAD_SIZE_MB` | `25` | Max upload size in MB |
| `DJANGO_LOG_LEVEL` | `INFO` | Console logging level |
| `DJANGO_SECURE_SSL_REDIRECT` | `False` | Redirect HTTP to HTTPS in production |
| `DJANGO_SESSION_COOKIE_SECURE` | `False` | Mark session cookies HTTPS-only |
| `DJANGO_CSRF_COOKIE_SECURE` | `False` | Mark CSRF cookies HTTPS-only |
| `DJANGO_SECURE_HSTS_SECONDS` | `0` | HSTS header duration (e.g., `31536000` behind HTTPS) |
| `DJANGO_TRUST_PROXY_SSL_HEADER` | `False` | Enable when running behind an HTTPS reverse proxy |

## Testing & Quality Checks

```bash
# Lint & format check
ruff check .
ruff format --check .

# Django checks
python manage.py check
python manage.py makemigrations --check --dry-run

# Automated tests
python manage.py test
```

## Deployment Notes

- Always run behind an HTTPS reverse proxy (e.g., Nginx/Caddy) in production with `DJANGO_DEBUG=False`, a unique `DJANGO_SECRET_KEY`, explicit `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and the `DJANGO_SECURE_*` flags enabled.
- Store `db.sqlite3` and `media/` outside Git on persistent, backed-up storage.
- Remember to back up both the SQLite database file and the `media/` directory together so database references remain consistent with files on disk.

## Contributing & Development Guidelines

- Keep `classes` and `courses` models consistent with `clean()` validation so every lesson's subject matches its assigned class/course.
- Run `ruff check .`, `ruff format --check .`, and `python manage.py test` before opening a pull request.
