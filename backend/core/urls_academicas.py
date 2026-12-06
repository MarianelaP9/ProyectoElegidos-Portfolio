from django.urls import path

from . import vistas_academicas as vistas


urlpatterns = [
    path("careers/", vistas.carreras, name="academicas_carreras"),
    path("courses/", vistas.ramos, name="academicas_ramos"),
    path("me/academic-profiles/<uuid:academic_term_id>/", vistas.perfil_endpoint, name="academicas_perfil"),
    path("me/academic-profiles/<uuid:academic_term_id>/status/", vistas.estado_perfil, name="academicas_estado_perfil"),
    path("events/<str:event_id>/eligibility/", vistas.elegibilidad, name="academicas_elegibilidad"),
]
