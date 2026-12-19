from django.contrib import admin

from classes.models import Classes, LessonsSchool, SciencesSchool


@admin.register(Classes)
class ClassesSchoolAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(SciencesSchool)
class SciencesSchoolAdmin(admin.ModelAdmin):
    list_display = ("scienceName", "classes")
    list_filter = ("classes",)
    list_select_related = ("classes",)
    search_fields = ("scienceName", "classes__name")
    ordering = ("classes__name", "scienceName")


@admin.register(LessonsSchool)
class LessonsSchoolAdmin(admin.ModelAdmin):
    list_display = ("lessonName", "time", "science", "classes", "file_type")
    list_filter = ("classes", "science")
    list_select_related = ("classes", "science")
    search_fields = ("lessonName", "science__scienceName", "classes__name")
    ordering = ("classes__name", "science__scienceName", "lessonName")
    fields = ("lessonName", "time", "pdfFile", ("science", "classes"))

    @admin.display(description="Fayl turi")
    def file_type(self, obj: LessonsSchool) -> str:
        return obj.file_extension.upper() if obj.pdfFile else "—"
