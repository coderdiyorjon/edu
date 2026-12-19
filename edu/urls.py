"""URL configuration for edu project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from courses.views import download_pdf, healthz, index

admin.site.site_header = "Javlon Domla — Boshqaruv paneli"
admin.site.site_title = "Darslar portali"
admin.site.index_title = "Sinflar, kurslar va darslar"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", healthz, name="healthz"),
    path("download/<str:model_type>/<int:lesson_id>/", download_pdf, name="download_pdf"),
    path("", index, name="index"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
