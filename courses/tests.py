import tempfile
from pathlib import Path
from unittest.mock import patch

import pymupdf
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from classes.models import Classes, LessonsSchool, SciencesSchool
from courses.models import Courses, LessonsUni, SciencesUni
from courses.services import clear_pdf_text_cache, find_lesson_ids_matching_pdf_text
from courses.views import csrf_failure


def _build_pdf_bytes(text: str) -> bytes:
    """Create a valid minimal in-memory PDF containing the given text."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class CoursesModelsTests(TestCase):
    def setUp(self):
        self.course_1 = Courses.objects.create(name="1-kurs")
        self.course_2 = Courses.objects.create(name="2-kurs")
        self.science_1 = SciencesUni.objects.create(name="Algoritm", course=self.course_1)
        self.science_2 = SciencesUni.objects.create(name="Kriptologiya", course=self.course_2)

    def test_lesson_clean_rejects_mismatched_course_and_science(self):
        lesson = LessonsUni(
            name="Mismatched Uni Lesson",
            time=2,
            course=self.course_1,
            science=self.science_2,
        )
        with self.assertRaises(ValidationError) as ctx:
            lesson.clean()
        self.assertIn("science", ctx.exception.message_dict)

    def test_lesson_rejects_unsafe_extension(self):
        lesson = LessonsUni(
            name="Unsafe",
            time=2,
            course=self.course_1,
            science=self.science_1,
            pdfFile=SimpleUploadedFile("payload.svg", b"<svg></svg>"),
        )
        with self.assertRaises(ValidationError) as ctx:
            lesson.full_clean()
        self.assertIn("pdfFile", ctx.exception.message_dict)


class PortalViewsAndServicesTests(TestCase):
    def setUp(self):
        clear_pdf_text_cache()
        self.temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

        self.class_1 = Classes.objects.create(name="1-Sinf")
        self.class_2 = Classes.objects.create(name="2-Sinf")
        self.sci_school_1 = SciencesSchool.objects.create(
            scienceName="Alifbe", classes=self.class_1
        )
        self.sci_school_2 = SciencesSchool.objects.create(
            scienceName="Alifbe", classes=self.class_2
        )

        self.course_1 = Courses.objects.create(name="1-kurs")
        self.sci_uni_1 = SciencesUni.objects.create(name="Kriptografiya", course=self.course_1)

        self.school_lesson_1 = LessonsSchool.objects.create(
            lessonName="Harflar olami",
            time=2,
            classes=self.class_1,
            science=self.sci_school_1,
        )
        self.school_lesson_1.pdfFile.save(
            "harflar.pdf",
            ContentFile(_build_pdf_bytes("Maxfiy qidiruv sozi: O'zbekiston")),
            save=True,
        )

        self.school_lesson_2 = LessonsSchool.objects.create(
            lessonName="Ikkinchi sinf darsi",
            time=1,
            classes=self.class_2,
            science=self.sci_school_2,
        )

        self.uni_lesson_1 = LessonsUni.objects.create(
            name="AES shifrlash",
            time=4,
            course=self.course_1,
            science=self.sci_uni_1,
        )
        self.uni_lesson_1.pdfFile.save(
            "aes_guide.docx",
            ContentFile(b"fake-docx-binary-content"),
            save=True,
        )

    def test_healthz_returns_ok(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_index_renders_both_sections_and_avoids_n_plus_one(self):
        with self.assertNumQueries(6):
            response = self.client.get(reverse("index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Harflar olami")
        self.assertContains(response, "AES shifrlash")
        # Actual extension displayed instead of hardcoded .pdf
        self.assertContains(response, ".DOCX")
        # Security headers
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")

    def test_science_id_filter_prevents_name_collision(self):
        response = self.client.get(reverse("index"), {"science_id": self.sci_school_1.id})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Harflar olami")
        self.assertNotContains(response, "Ikkinchi sinf darsi")
        self.assertFalse(response.context["show_uni_section"])

    def test_course_science_id_filter_hides_school_section(self):
        response = self.client.get(reverse("index"), {"course_science_id": self.sci_uni_1.id})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AES shifrlash")
        self.assertFalse(response.context["show_school_section"])

    def test_legacy_query_params_remain_compatible(self):
        res_school = self.client.get(reverse("index"), {"science": "Alifbe"})
        self.assertEqual(res_school.status_code, 200)
        self.assertContains(res_school, "Harflar olami")
        self.assertContains(res_school, "Ikkinchi sinf darsi")

        res_uni = self.client.get(reverse("index"), {"course": "Kriptografiya"})
        self.assertEqual(res_uni.status_code, 200)
        self.assertContains(res_uni, "AES shifrlash")

    def test_invalid_science_id_does_not_error(self):
        response = self.client.get(reverse("index"), {"science_id": "not-a-number"})
        self.assertEqual(response.status_code, 200)

    def test_search_matches_title_and_pdf_content(self):
        # Match by lesson title (lesson has no PDF)
        res_title = self.client.get(reverse("index"), {"page-header-search-input": "Ikkinchi sinf"})
        self.assertEqual(res_title.status_code, 200)
        self.assertContains(res_title, "Ikkinchi sinf darsi")
        self.assertNotContains(res_title, "Harflar olami")

        # Match inside PDF content
        res_pdf = self.client.get(reverse("index"), {"page-header-search-input": "O'zbekiston"})
        self.assertEqual(res_pdf.status_code, 200)
        self.assertContains(res_pdf, "Harflar olami")
        self.assertNotContains(res_pdf, "Ikkinchi sinf darsi")

    def test_pdf_search_skips_non_pdf_and_uses_cache(self):
        lessons = [self.school_lesson_1, self.uni_lesson_1]
        with patch("courses.services.pymupdf.open", wraps=pymupdf.open) as mock_open:
            first = find_lesson_ids_matching_pdf_text(lessons, "Maxfiy")
            second = find_lesson_ids_matching_pdf_text(lessons, "O'zbekiston")
        self.assertEqual(first, [self.school_lesson_1.id])
        self.assertEqual(second, [self.school_lesson_1.id])
        # Called only once for the single PDF; non-PDF skipped and second search hit cache.
        self.assertEqual(mock_open.call_count, 1)

    def test_download_preserves_real_extension_and_sets_nosniff(self):
        response = self.client.get(
            reverse("download_pdf", args=["uni", self.uni_lesson_1.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        disposition = response["Content-Disposition"]
        self.assertIn("attachment", disposition)
        self.assertIn(".docx", disposition)
        self.assertNotIn("pdfFilesUniversity", disposition)
        response.close()

    def test_download_error_paths(self):
        # Invalid model type -> 400
        res_bad_type = self.client.get(reverse("download_pdf", args=["other", 1]))
        self.assertEqual(res_bad_type.status_code, 400)

        # Lesson with no file -> 404 (not 500)
        res_empty = self.client.get(
            reverse("download_pdf", args=["school", self.school_lesson_2.id]),
        )
        self.assertEqual(res_empty.status_code, 404)

        # Missing file on disk -> 404 (not 500)
        Path(self.school_lesson_1.pdfFile.path).unlink()
        res_missing = self.client.get(
            reverse("download_pdf", args=["school", self.school_lesson_1.id]),
        )
        self.assertEqual(res_missing.status_code, 404)

        # POST disallowed -> 405
        res_post = self.client.post(
            reverse("download_pdf", args=["uni", self.uni_lesson_1.id]),
        )
        self.assertEqual(res_post.status_code, 405)

    def test_download_blocks_path_traversal_outside_media_root(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as outside_file:
            outside_file.write(b"secret")
            outside_path = Path(outside_file.name)
        self.addCleanup(lambda: outside_path.unlink(missing_ok=True))

        self.school_lesson_2.pdfFile.name = str(outside_path)
        self.school_lesson_2.save()

        response = self.client.get(
            reverse("download_pdf", args=["school", self.school_lesson_2.id]),
        )
        self.assertEqual(response.status_code, 404)

    def test_csrf_failure_returns_403(self):
        request = RequestFactory().post("/")
        response = csrf_failure(request, reason="CSRF token missing.")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "403", status_code=403)
