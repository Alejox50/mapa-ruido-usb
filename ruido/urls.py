from django.urls import path
from . import views, mejoras

urlpatterns = [
    path("", views.index, name="index"),
    path("api/horas/", views.api_horas),
    path("api/mapa/", views.api_mapa),
    path("api/serie/", views.api_serie),
    # Mejoras
    path("api/subir/", mejoras.api_subir),
    path("api/recalcular/", mejoras.api_recalcular),
    path("api/exportar/", mejoras.api_exportar),
    path("api/alertas/", mejoras.api_alertas),
    path("api/plantilla/", mejoras.api_plantilla),
]