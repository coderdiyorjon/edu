"""Views for the educational lessons portal."""

import logging

from django.db import connection
from django.db.models import Prefetch, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from classes.models import Classes, LessonsSchool, SciencesSchool
from courses.models import Courses, LessonsUni, SciencesUni
from courses.services import (
    build_download_filename,
    find_lesson_ids_matching_pdf_text,
    guess_content_type,
    resolve_safe_media_path,
)

logger = logging.getLogger(__name__)


def _parse_positive_int(value: str | None) -> int | None:
    if not value:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


@require_safe
def healthz(request):
    """Lightweight readiness/liveness endpoint verifying database connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check database query failed")
        return JsonResponse({"status": "error"}, status=503)
    return JsonResponse({"status": "ok"}, status=200)


@require_safe
def index(request):
    """Display school and university lessons with filtering and combined DB + PDF search."""
    search_query = request.GET.get("page-header-search-input", "").strip()

    selected_science_id = _parse_positive_int(request.GET.get("science_id"))
    selected_course_science_id = _parse_positive_int(request.GET.get("course_science_id"))
    # Backward-compatible query parameters from the original sidebar links
    selected_science = request.GET.get("science", "").strip() or None
    selected_course = request.GET.get("course", "").strip() or None

    classes_school = Classes.objects.prefetch_related(
        Prefetch(
            "sciencesschool_set",
            queryset=SciencesSchool.objects.order_by("scienceName"),
            to_attr="sciences",
        )
    )
    courses_uni = Courses.objects.prefetch_related(
        Prefetch(
            "sciencesuni_set",
            queryset=SciencesUni.objects.order_by("name"),
            to_attr="sciences",
        )
    )

    school_qs = LessonsSchool.objects.select_related("classes", "science")
    uni_qs = LessonsUni.objects.select_related("course", "science")

    show_school_section = True
    show_uni_section = True
    active_filter_label = None
    active_filter_group = None

    if selected_science_id is not None:
        science_obj = (
            SciencesSchool.objects.select_related("classes").filter(id=selected_science_id).first()
        )
        if science_obj is not None:
            school_qs = school_qs.filter(science=science_obj)
            show_uni_section = False
            active_filter_label = science_obj.scienceName
            active_filter_group = science_obj.classes.name
        else:
            school_qs = school_qs.none()
            show_uni_section = False
    elif selected_course_science_id is not None:
        science_obj = (
            SciencesUni.objects.select_related("course")
            .filter(id=selected_course_science_id)
            .first()
        )
        if science_obj is not None:
            uni_qs = uni_qs.filter(science=science_obj)
            show_school_section = False
            active_filter_label = science_obj.name
            active_filter_group = science_obj.course.name
        else:
            uni_qs = uni_qs.none()
            show_school_section = False
    elif selected_science:
        school_qs = school_qs.filter(science__scienceName=selected_science)
        show_uni_section = False
        active_filter_label = selected_science
        active_filter_group = "Sinflar"
    elif selected_course:
        uni_qs = uni_qs.filter(science__name=selected_course)
        show_school_section = False
        active_filter_label = selected_course
        active_filter_group = "Kurslar"

    if search_query:
        if show_school_section:
            school_pdf_ids = find_lesson_ids_matching_pdf_text(school_qs, search_query)
            school_qs = school_qs.filter(
                Q(lessonName__icontains=search_query)
                | Q(science__scienceName__icontains=search_query)
                | Q(classes__name__icontains=search_query)
                | Q(id__in=school_pdf_ids)
            )
        if show_uni_section:
            uni_pdf_ids = find_lesson_ids_matching_pdf_text(uni_qs, search_query)
            uni_qs = uni_qs.filter(
                Q(name__icontains=search_query)
                | Q(science__name__icontains=search_query)
                | Q(course__name__icontains=search_query)
                | Q(id__in=uni_pdf_ids)
            )

    lessons_school = list(school_qs) if show_school_section else []
    lessons_uni = list(uni_qs) if show_uni_section else []

    context = {
        "title": "Javlon Domla Zo'r",
        "classesSchool": classes_school,
        "coursesSchool": courses_uni,
        "Lessonschool": lessons_school,
        "Lessonsuni": lessons_uni,
        "show_school_section": show_school_section,
        "show_uni_section": show_uni_section,
        "school_count": len(lessons_school),
        "uni_count": len(lessons_uni),
        "total_count": len(lessons_school) + len(lessons_uni),
        "selected_science_id": selected_science_id,
        "selected_course_science_id": selected_course_science_id,
        "selected_science": selected_science,
        "selected_course": selected_course,
        "active_filter_label": active_filter_label,
        "active_filter_group": active_filter_group,
        "search_query": search_query,
    }
    return render(request, "index.html", context)


@require_safe
def download_pdf(request, lesson_id: int, model_type: str):
    """Safely stream an attached lesson file as a download attachment."""
    if model_type == "school":
        lesson = get_object_or_404(LessonsSchool, id=lesson_id)
        lesson_title = lesson.lessonName
    elif model_type == "uni":
        lesson = get_object_or_404(LessonsUni, id=lesson_id)
        lesson_title = lesson.name
    else:
        return HttpResponse("Noto'g'ri dars turi.", status=400)

    resolved_path = resolve_safe_media_path(lesson.pdfFile)
    if resolved_path is None:
        raise Http404("Fayl topilmadi.")

    download_name = build_download_filename(lesson_title, resolved_path)
    content_type = guess_content_type(resolved_path)

    response = FileResponse(
        resolved_path.open("rb"),
        as_attachment=True,
        filename=download_name,
        content_type=content_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


def csrf_failure(request, reason: str = ""):
    """Render a styled HTTP 403 CSRF error page."""
    logger.warning("CSRF verification failed for path %s: %s", request.path, reason)
    return render(
        request,
        "csrf_failure.html",
        {"reason": reason},
        status=403,
    )
