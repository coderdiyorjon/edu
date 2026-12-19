from django.core.exceptions import ValidationError
from django.db import models

from edu.uploads import (
    LessonFileMixin,
    lesson_file_extension_validator,
    validate_lesson_file_size,
)


class Courses(models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        verbose_name = "Course"
        verbose_name_plural = "Courses"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class SciencesUni(models.Model):
    name = models.CharField(max_length=100)
    course = models.ForeignKey(to=Courses, on_delete=models.CASCADE)

    class Meta:
        verbose_name = "Science"
        verbose_name_plural = "Sciences"
        ordering = ("course__name", "name")

    def __str__(self) -> str:
        return f"{self.name} ({self.course.name})"


class LessonsUni(LessonFileMixin, models.Model):
    name = models.CharField(max_length=100)
    time = models.PositiveIntegerField()
    pdfFile = models.FileField(
        upload_to="pdfFilesUniversity",
        null=True,
        blank=True,
        validators=[lesson_file_extension_validator],
    )
    course = models.ForeignKey(to=Courses, on_delete=models.CASCADE)
    science = models.ForeignKey(to=SciencesUni, on_delete=models.CASCADE)

    class Meta:
        verbose_name = "Lesson"
        verbose_name_plural = "Lessons"
        ordering = ("course__name", "science__name", "name")

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        errors: dict[str, ValidationError | str] = {}
        if self.science_id and self.course_id and self.science.course_id != self.course_id:
            errors["science"] = (
                f"Tanlangan fan ('{self.science.name}') '{self.course.name}' kursiga tegishli emas."
            )
        if self.pdfFile:
            try:
                validate_lesson_file_size(self.pdfFile)
            except ValidationError as exc:
                errors["pdfFile"] = exc
        if errors:
            raise ValidationError(errors)
