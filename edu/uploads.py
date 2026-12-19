"""Shared file-upload validators and metadata helpers for lesson models."""

import os
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

# Includes all file types currently stored in media/ plus common educational formats.
ALLOWED_LESSON_EXTENSIONS = (
    "pdf",
    "doc",
    "docx",
    "ppt",
    "pptx",
    "xls",
    "xlsx",
    "txt",
    "jpg",
    "jpeg",
    "png",
    "gif",
    "zip",
    "rar",
)

lesson_file_extension_validator = FileExtensionValidator(
    allowed_extensions=ALLOWED_LESSON_EXTENSIONS,
)


def validate_lesson_file_size(file_field) -> None:
    """Validate that an uploaded lesson file does not exceed the configured size limit."""
    if not file_field:
        return

    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_BYTES", 25 * 1024 * 1024)
    try:
        file_size = file_field.size
    except (FileNotFoundError, OSError, ValueError):
        return

    if file_size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValidationError(
            f"Fayl hajmi {max_mb:.0f} MB dan oshmasligi kerak.",
        )


class LessonFileMixin:
    """Convenience properties for lesson models that attach an optional file."""

    @property
    def filename(self) -> str:
        """Return the base filename without storage subdirectory prefixes."""
        if not self.pdfFile:
            return ""
        return os.path.basename(self.pdfFile.name)

    @property
    def file_extension(self) -> str:
        """Return the lowercase extension without leading dot (e.g. 'pdf', 'docx')."""
        if not self.pdfFile:
            return ""
        return Path(self.pdfFile.name).suffix.lstrip(".").lower()

    @property
    def is_pdf(self) -> bool:
        """Return True when the attached file has a .pdf extension."""
        return self.file_extension == "pdf"

    @property
    def file_icon_class(self) -> str:
        """Return a FontAwesome icon class suited to the attached file type."""
        ext = self.file_extension
        if ext == "pdf":
            return "fa-file-pdf text-danger"
        if ext in {"doc", "docx"}:
            return "fa-file-word text-primary"
        if ext in {"ppt", "pptx"}:
            return "fa-file-powerpoint text-warning"
        if ext in {"xls", "xlsx"}:
            return "fa-file-excel text-success"
        if ext in {"jpg", "jpeg", "png", "gif"}:
            return "fa-file-image text-info"
        if ext in {"zip", "rar"}:
            return "fa-file-archive text-secondary"
        if ext == "txt":
            return "fa-file-alt text-secondary"
        return "fa-file text-secondary"
