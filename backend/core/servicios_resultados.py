from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F
from django.utils import timezone

from .modelos_contenidos import Publicacion
from .models import Cuenta, Evento, Proyecto, RegistroCambioEvento, Voto


CAMPOS_PUBLICACION = ("resultados_publicados", "public_vote")
CAMPOS_AUDITADOS = (
    "votacion_abre", "votacion_cierra", "zona_horaria", "control_votacion", "estado_publicacion",
    *CAMPOS_PUBLICACION,
)


def autorizado_resultados(cuenta, evento, *, publicar=False):
    if not cuenta.is_authenticated or not cuenta.is_active or not cuenta.is_staff:
        return False
    if cuenta.is_superuser:
        return True
    permiso = "publicar_resultados_evento" if publicar else "ver_resultados_evento"
    return cuenta.has_perm(f"core.{permiso}") and evento.administradores_resultados.filter(pk=cuenta.pk).exists()


def _valor_auditoria(valor):
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return valor


def guardar_evento_auditado(*, evento, actor):
    """Guarda configuración y auditoría juntas, coordinándose con el voto."""
    with transaction.atomic():
        anterior = Evento.objects.select_for_update().get(pk=evento.pk) if not evento._state.adding else None
        permiso = "core.change_evento" if anterior else "core.add_evento"
        if not actor.is_authenticated or not actor.is_active or not actor.is_staff or not actor.has_perm(permiso):
            raise PermissionDenied
        cambios = {
            campo: {"antes": _valor_auditoria(getattr(anterior, campo)) if anterior else None,
                    "despues": _valor_auditoria(getattr(evento, campo))}
            for campo in CAMPOS_AUDITADOS
            if anterior is None or getattr(anterior, campo) != getattr(evento, campo)
        }
        if any(campo in cambios and (anterior is not None or getattr(evento, campo)) for campo in CAMPOS_PUBLICACION):
            if not (actor.is_superuser or anterior and autorizado_resultados(actor, anterior, publicar=True)):
                raise PermissionDenied
        evento.full_clean()
        evento.save()
        if cambios:
            RegistroCambioEvento.objects.create(evento=evento, actor=actor, cambios=cambios)
    return evento


def calcular_conteos(evento, *, solo_publicados=False):
    """Dos consultas, sin cargar cuentas ni elecciones individuales en Python."""
    tipos = [valor for valor, _ in Cuenta.Rol.choices]
    proyectos = Proyecto.objects.filter(evento=evento)
    if solo_publicados:
        proyectos = proyectos.filter(estado_publicacion=Publicacion.PUBLICADO)
    proyectos = list(proyectos.order_by("titulo", "id"))
    filas = {
        proyecto.pk: {
            "project_id": str(proyecto.pk), "title": proyecto.titulo,
            "publication_status": proyecto.estado_publicacion,
            "vote_count": 0, "counts_by_type": {tipo: 0 for tipo in tipos},
            "unknown_type_count": 0, "weighted_score": None, "rank": None,
        }
        for proyecto in proyectos
    }
    votos = Voto.objects.filter(evento=evento, proyecto__evento=evento)
    if solo_publicados:
        votos = votos.filter(proyecto__estado_publicacion=Publicacion.PUBLICADO)
    grupos = votos.values("proyecto_id", "tipo_votante").annotate(total=Count("pk"))
    for grupo in grupos:
        fila = filas[grupo["proyecto_id"]]
        fila["vote_count"] += grupo["total"]
        if grupo["tipo_votante"] in fila["counts_by_type"]:
            fila["counts_by_type"][grupo["tipo_votante"]] += grupo["total"]
        else:
            fila["unknown_type_count"] += grupo["total"]

    resultados = list(filas.values())
    resultados.sort(key=lambda fila: (-fila["vote_count"], fila["title"], fila["project_id"]))
    anterior = None
    posicion = None
    for indice, fila in enumerate(resultados, 1):
        # Se conserva el campo del contrato, pero cada voto vale exactamente uno,
        # incluso si su tipo histórico es desconocido.
        fila["weighted_score"] = fila["vote_count"]
        if fila["vote_count"] > 0:
            if fila["vote_count"] != anterior:
                posicion = indice
            fila["rank"] = posicion
            anterior = fila["vote_count"]
    return resultados


def resultados_publicables(evento, filas):
    return (
        evento.estado_publicacion == Publicacion.PUBLICADO
        and evento.estado_votacion(timezone.now()) == "closed"
        and not any(fila["vote_count"] and fila["publication_status"] != Publicacion.PUBLICADO for fila in filas)
        and not Voto.objects.filter(evento=evento).exclude(proyecto__evento_id=F("evento_id")).exists()
    )


def datos_resultados(evento, filas):
    return {
        "event_id": str(evento.pk),
        "results_visibility": "published" if evento.resultados_publicados or evento.public_vote else "private",
        "calculated_at": timezone.now().isoformat().replace("+00:00", "Z"),
        "methodology": {
            "weighting_rule": "Cada voto vale 1, sin distinción de tipo de votante.",
            "tie_rule": "Sin desempate: los proyectos con igual cantidad de votos mantienen el empate.",
        },
        "results": [
            {
                "project_id": fila["project_id"], "title": fila["title"],
                "vote_count": fila["vote_count"], "rank": fila["rank"],
                "weighted_score": fila["weighted_score"],
            }
            for fila in filas if not (evento.resultados_publicados or evento.public_vote) or fila["publication_status"] == Publicacion.PUBLICADO
        ],
    }
