from django.urls import path

from . import vistas_votacion as vistas


urlpatterns = [
    path("events/<str:event_id>/ballot/", vistas.papeleta, name="votacion_papeleta"),
    path("events/<str:event_id>/ballot/votes/", vistas.votar_papeleta, name="votacion_papeleta_votar"),
    path("events/<str:event_id>/votes/", vistas.votar, name="votacion_votar"),
    path("events/<str:event_id>/participation/", vistas.participacion, name="votacion_participacion"),
]
