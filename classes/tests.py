from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from classes.models import Classes, LessonsSchool, SciencesSchool


class ClassesModelsTests(TestCase):
    def setUp(self):
        self.class_1 = Classes.objects.create(name="1-Sinf")
        self.class_2 = Classes.objects.create(name="2-Sinf")
        self.science_1 = SciencesSchool.objects.create(
            scienceName="Matematika", classes=self.class_1
        )
        self.science_2 = SciencesSchool.objects.create(scienceName="Odobnoma", classes=self.class_2)

    def test_string_representations_and_ordering(self):
        self.assertEqual(str(self.class_1), "1-Sinf")
        self.assertEqual(str(self.science_1), "Matematika (1-Sinf)")
        self.assertEqual(list(Classes.objects.all()), [self.class_1, self.class_2])

    def test_lesson_clean_rejects_mismatched_class_and_science(self):
        lesson = LessonsSchool(
            lessonName="Mismatched Lesson",
            time=2,
            classes=self.class_1,
            science=self.science_2,
        )
        with self.assertRaises(ValidationError) as ctx:
            lesson.clean()
        self.assertIn("science", ctx.exception.message_dict)

    def test_lesson_accepts_allowed_extensions_and_rejects_unsafe_extensions(self):
        for ext in ("pdf", "doc", "docx", "pptx", "xlsx", "jpg", "gif"):
            lesson = LessonsSchool(
                lessonName=f"Lesson {ext}",
                time=1,
                classes=self.class_1,
                science=self.science_1,
                pdfFile=SimpleUploadedFile(f"sample.{ext}", b"content"),
            )
            lesson.full_clean()

        for bad_ext in ("html", "svg", "js", "py", "exe"):
            lesson = LessonsSchool(
                lessonName=f"Bad {bad_ext}",
                time=1,
                classes=self.class_1,
                science=self.science_1,
                pdfFile=SimpleUploadedFile(f"evil.{bad_ext}", b"bad"),
            )
            with self.assertRaises(ValidationError) as ctx:
                lesson.full_clean()
            self.assertIn("pdfFile", ctx.exception.message_dict)

    @override_settings(MAX_UPLOAD_SIZE_BYTES=10)
    def test_lesson_clean_enforces_max_upload_size(self):
        lesson = LessonsSchool(
            lessonName="Too Large",
            time=1,
            classes=self.class_1,
            science=self.science_1,
            pdfFile=SimpleUploadedFile("large.pdf", b"0123456789abcdef"),
        )
        with self.assertRaises(ValidationError) as ctx:
            lesson.full_clean()
        self.assertIn("pdfFile", ctx.exception.message_dict)

    def test_lesson_file_mixin_properties(self):
        empty = LessonsSchool(
            lessonName="No File",
            time=1,
            classes=self.class_1,
            science=self.science_1,
        )
        self.assertEqual(empty.filename, "")
        self.assertEqual(empty.file_extension, "")
        self.assertFalse(empty.is_pdf)

        pdf = LessonsSchool(
            lessonName="With PDF",
            time=1,
            classes=self.class_1,
            science=self.science_1,
            pdfFile="pdfFilesSchool/test_doc.PDF",
        )
        self.assertEqual(pdf.filename, "test_doc.PDF")
        self.assertEqual(pdf.file_extension, "pdf")
        self.assertTrue(pdf.is_pdf)
        self.assertIn("fa-file-pdf", pdf.file_icon_class)

    def test_admin_changelist_loads(self):
        user_model = get_user_model()
        admin_user = user_model.objects.create_superuser(
            username="admin_test",
            email="admin@example.com",
            password="strong-test-password-123",
        )
        self.client.force_login(admin_user)
        LessonsSchool.objects.create(
            lessonName="Algebra asoslari",
            time=2,
            classes=self.class_1,
            science=self.science_1,
        )
        for view_name in (
            "admin:classes_classes_changelist",
            "admin:classes_sciencesschool_changelist",
            "admin:classes_lessonsschool_changelist",
        ):
            response = self.client.get(reverse(view_name))
            self.assertEqual(response.status_code, 200)
