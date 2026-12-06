from django.urls import path

from . import vistas_contenidos as vistas


urlpatterns = [
    path("events/", vistas.eventos, name="contenido_eventos"),
    path("events/<str:event_id>/", vistas.evento, name="contenido_evento"),
    path("events/<str:event_id>/projects/", vistas.proyectos, name="contenido_proyectos"),
    path("events/<str:event_id>/projects/<str:project_id>/", vistas.proyecto, name="contenido_proyecto"),
    path("events/<str:event_id>/projects/<str:project_id>/images/", vistas.imagenes, name="contenido_imagenes"),
    path("events/<str:event_id>/news/", vistas.noticias, name="contenido_noticias"),
    path("events/<str:event_id>/stands/", vistas.stands, name="contenido_stands"),
    path("content/images/projects/<uuid:pk>/", vistas.imagen_proyecto, name="contenido_imagen_proyecto"),
    path("content/images/news/<uuid:pk>/", vistas.imagen_noticia, name="contenido_imagen_noticia"),
    path("events/<str:event_id>/results/", vistas.resultados_publicos, name="contenido_resultados"),
]
