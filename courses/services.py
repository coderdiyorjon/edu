"""Service helpers for safe lesson file handling and PDF full-text search."""

import logging
import mimetypes
from functools import lru_cache
from pathlib import Path

import pymupdf
from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.utils.text import get_valid_filename

logger = logging.getLogger(__name__)


def resolve_safe_media_path(file_field) -> Path | None:
    """
    Resolve a FieldFile path and verify it stays strictly within MEDIA_ROOT.

    Returns the resolved Path when the file exists on disk inside MEDIA_ROOT,
    otherwise returns None.
    """
    if not file_field or not getattr(file_field, "name", ""):
        return None

    try:
        media_root = Path(settings.MEDIA_ROOT).resolve()
        candidate = Path(file_field.path).resolve()
    except (OSError, ValueError, SuspiciousFileOperation):
        logger.warning(
            "Invalid media path encountered for file %r", getattr(file_field, "name", "")
        )
        return None

    try:
        candidate.relative_to(media_root)
    except ValueError:
        logger.warning("Blocked path outside MEDIA_ROOT: %s", candidate)
        return None

    if not candidate.is_file():
        logger.warning("Referenced media file missing on disk: %s", candidate)
        return None

    return candidate


@lru_cache(maxsize=256)
def _extract_pdf_text_cached(pdf_path: str, mtime_ns: int, file_size: int) -> str:
    """Extract and lowercase text from a PDF file, cached by path, mtime, and size."""
    chunks: list[str] = []
    with pymupdf.open(pdf_path) as document:
        for page in document:
            chunks.append(page.get_text())
    return "\n".join(chunks).lower()


def clear_pdf_text_cache() -> None:
    """Clear the in-memory PDF text cache."""
    _extract_pdf_text_cached.cache_clear()


def find_lesson_ids_matching_pdf_text(lessons, search_query: str) -> list[int]:
    """
    Return IDs of lessons whose attached PDF file contains `search_query`.

    Non-PDF files, missing files, unsafe paths, and unreadable PDFs are skipped safely.
    """
    normalized_query = search_query.strip().lower()
    if not normalized_query:
        return []

    matched_ids: list[int] = []
    for lesson in lessons:
        if not lesson.is_pdf:
            continue

        pdf_path = resolve_safe_media_path(lesson.pdfFile)
        if pdf_path is None:
            continue

        try:
            stat = pdf_path.stat()
            text = _extract_pdf_text_cached(str(pdf_path), stat.st_mtime_ns, stat.st_size)
        except Exception:
            logger.exception("Failed to read PDF content from %s", pdf_path)
            continue

        if normalized_query in text:
            matched_ids.append(lesson.id)

    return matched_ids


def build_download_filename(lesson_title: str, resolved_path: Path) -> str:
    """
    Build a safe download filename preserving the actual file extension.

    Uses the lesson title when valid and falls back to the stored basename.
    """
    suffix = resolved_path.suffix.lower()
    clean_title = get_valid_filename(lesson_title).strip("._")
    if clean_title:
        if suffix and not clean_title.lower().endswith(suffix):
            return f"{clean_title}{suffix}"
        return clean_title
    return get_valid_filename(resolved_path.name) or f"lesson{suffix}"


def guess_content_type(resolved_path: Path) -> str:
    """Return a best-effort MIME type for the given file path."""
    guessed, _ = mimetypes.guess_type(str(resolved_path))
    return guessed or "application/octet-stream"
