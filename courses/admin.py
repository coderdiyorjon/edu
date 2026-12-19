from django.contrib import admin

from courses.models import Courses, LessonsUni, SciencesUni


@admin.register(Courses)
class CoursesUniAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(SciencesUni)
class SciencesUniAdmin(admin.ModelAdmin):
    list_display = ("name", "course")
    list_filter = ("course",)
    list_select_related = ("course",)
    search_fields = ("name", "course__name")
    ordering = ("course__name", "name")


@admin.register(LessonsUni)
class LessonsUniAdmin(admin.ModelAdmin):
    list_display = ("name", "time", "science", "course", "file_type")
    list_filter = ("course", "science")
    list_select_related = ("course", "science")
    search_fields = ("name", "science__name", "course__name")
    ordering = ("course__name", "science__name", "name")
    fields = ("name", "time", "pdfFile", ("science", "course"))

    @admin.display(description="Fayl turi")
    def file_type(self, obj: LessonsUni) -> str:
        return obj.file_extension.upper() if obj.pdfFile else "—"
