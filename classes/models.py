from django.core.exceptions import ValidationError
from django.db import models

from edu.uploads import (
    LessonFileMixin,
    lesson_file_extension_validator,
    validate_lesson_file_size,
)


class Classes(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = "Class"
        verbose_name_plural = "Classes"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class SciencesSchool(models.Model):
    scienceName = models.CharField(max_length=100)
    classes = models.ForeignKey(to=Classes, on_delete=models.CASCADE)

    class Meta:
        verbose_name = "Science"
        verbose_name_plural = "Sciences"
        ordering = ("classes__name", "scienceName")

    def __str__(self) -> str:
        return f"{self.scienceName} ({self.classes.name})"


class LessonsSchool(LessonFileMixin, models.Model):
    lessonName = models.CharField(max_length=100)
    time = models.PositiveSmallIntegerField()
    pdfFile = models.FileField(
        upload_to="pdfFilesSchool",
        blank=True,
        null=True,
        validators=[lesson_file_extension_validator],
    )
    classes = models.ForeignKey(to=Classes, on_delete=models.CASCADE)
    science = models.ForeignKey(to=SciencesSchool, on_delete=models.CASCADE)

    class Meta:
        verbose_name = "Lesson"
        verbose_name_plural = "Lessons"
        ordering = ("classes__name", "science__scienceName", "lessonName")

    def __str__(self) -> str:
        return self.lessonName

    def clean(self) -> None:
        super().clean()
        errors: dict[str, ValidationError | str] = {}
        if self.science_id and self.classes_id and self.science.classes_id != self.classes_id:
            errors["science"] = (
                f"Tanlangan fan ('{self.science.scienceName}') "
                f"'{self.classes.name}' sinfiga tegishli emas."
            )
        if self.pdfFile:
            try:
                validate_lesson_file_size(self.pdfFile)
            except ValidationError as exc:
                errors["pdfFile"] = exc
        if errors:
            raise ValidationError(errors)
