"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from config.salud import health
from core import views as vistas_autenticacion
from core import vistas_auditoria
from core import vistas_inscripcion
from core import vistas_invitados
from core import vistas_control_votacion


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', health),
    path('api/auth/csrf/', vistas_autenticacion.csrf),
    path('api/auth/login/', vistas_autenticacion.login),
    path('api/auth/register/', vistas_inscripcion.inscripcion),
    path('api/auth/confirm-registration/', vistas_inscripcion.confirmar),
    path('api/auth/resend-registration/', vistas_inscripcion.reenviar),
    path('api/auth/registration-options/', vistas_inscripcion.opciones_inscripcion),
    path('api/auth/logout/', vistas_autenticacion.logout),
    path('api/auth/session/', vistas_autenticacion.sesion),
    path('api/auth/change-password/', vistas_autenticacion.cambiar_clave),
    path('api/me/', vistas_autenticacion.yo),
    path('api/auditoria/', vistas_auditoria.panel),
    path('api/gestion-invitados/', vistas_invitados.lista),
    path('api/gestion-invitados/importar/', vistas_invitados.importar),
    path('api/gestion-invitados/plantilla/', vistas_invitados.plantilla),
    path('api/gestion-invitados/invitar-pendientes/', vistas_invitados.invitar_pendientes),
    path('api/gestion-invitados/<uuid:cuenta_id>/invitar/', vistas_invitados.invitar),
    path('api/gestion-votacion/', vistas_control_votacion.lista),
    path('api/gestion-votacion/<uuid:event_id>/', vistas_control_votacion.cambiar),
    path('api/auditoria/estudiantes/', vistas_auditoria.estudiantes),
    path('api/auditoria/invitados/', vistas_auditoria.invitados),
    path('api/auditoria/votos/consultoria/', vistas_auditoria.votos_consultoria),
    path('api/auditoria/votos/especialidad/', vistas_auditoria.votos_especialidad),
    path('api/auditoria/votos/iot/', vistas_auditoria.votos_iot),
    path('api/', include('core.urls_academicas')),
    path('api/', include('core.urls_votacion')),
    path('api/', include('core.urls_contenidos')),
]

# En desarrollo local Django sirve las imágenes subidas; en producción lo hace Caddy
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
