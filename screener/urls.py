from django.conf import settings
from django.contrib import admin
from django.urls import path, include
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("stocks.api.urls")),
]

if not settings.DEBUG:
    urlpatterns.insert(0, path("static/<path:path>", serve, {"document_root": settings.STATIC_ROOT}))
