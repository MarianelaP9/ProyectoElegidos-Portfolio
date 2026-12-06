"""Papeleta de las convocatorias del mismo período académico."""
import re
import unicodedata
from uuid import uuid5

from django.db import transaction
from django.utils import timezone

from .models import Cuenta, Evento, Proyecto, Voto
from .servicios_votacion import ErrorVotacion

CATEGORIAS_BASE = (("consultoria", "Proyecto de consultoría"), ("especialidad", "Proyecto de especialidad 03"))
CATEGORIAS = (*CATEGORIAS_BASE, ("iot", "Proyecto de la Feria IoT"))


def categoria_evento(titulo):
    texto = ''.join(c for c in unicodedata.normalize('NFKD', titulo.lower()) if not unicodedata.combining(c))
    if re.search(r'\bconsultoria\b', texto):
        return 'consultoria'
    if re.search(r'\bespecialidad\s+(iii|0?3)\b', texto):
        return 'especialidad'
    if texto.strip() == 'fundamentos de iot' or re.search(r'\bferia\s+(?:de\s+proyectos\s+)?iot\b', texto):
        return 'iot'
    return None


def eventos_papeleta(evento_id, *, bloquear=False):
    evento = Evento.objects.filter(pk=evento_id, estado_publicacion='published').first()
    if evento is None:
        raise ErrorVotacion('NOT_FOUND', 'La convocatoria no existe.', 404)
    if categoria_evento(evento.titulo) is None:
        raise ErrorVotacion('BALLOT_NOT_APPLICABLE', 'Esta convocatoria usa votación individual.', 409)
    consulta = Evento.objects.filter(periodo_academico_id=evento.periodo_academico_id, estado_publicacion='published').order_by('id')
    if bloquear:
        consulta = consulta.select_for_update()
    grupos = {clave: [] for clave, _ in CATEGORIAS}
    for registro in consulta:
        categoria = categoria_evento(registro.titulo)
        if categoria:
            grupos[categoria].append(registro)
    if not any(registro.pk == evento.pk for grupo in grupos.values() for registro in grupo):
        raise ErrorVotacion('BALLOT_UNAVAILABLE', 'La convocatoria cambió. Vuelve a abrir su ficha para votar.', 409)
    if any(len(grupo) > 1 for grupo in grupos.values()):
        raise ErrorVotacion('BALLOT_UNAVAILABLE', 'La organización debe publicar una sola convocatoria por categoría en este período.', 409)
    return {clave: grupo[0] for clave, grupo in grupos.items() if grupo}


def datos_papeleta(cuenta, eventos):
    votos = {v.evento_id: v for v in Voto.objects.filter(cuenta=cuenta, evento__in=eventos.values()).select_related('proyecto')}
    categorias = []
    ahora = timezone.now()
    cuenta_habilitada = cuenta.is_active and cuenta.validado and not cuenta.es_auditor
    for clave, etiqueta in CATEGORIAS:
        evento = eventos.get(clave)
        if evento is None:
            continue
        voto = votos.get(evento.pk)
        estado = evento.estado_votacion(ahora)
        proyectos = list(Proyecto.objects.filter(evento=evento, estado_publicacion='published', es_elegible=True).order_by('titulo', 'id').values('id', 'titulo'))
        categorias.append({
            'key': clave, 'label': etiqueta, 'event_id': str(evento.pk), 'event_title': evento.titulo,
            'voting_status': estado,
            'can_vote': cuenta_habilitada and voto is None and estado == 'open' and bool(proyectos),
            'projects': [{'project_id': str(p['id']), 'title': p['titulo']} for p in proyectos],
            'vote': {'project_id': str(voto.proyecto_id), 'project_title': voto.proyecto.titulo, 'registered_at': voto.registrado_en.isoformat()} if voto else None,
        })
    pendientes = [c for c in categorias if not c['vote']]
    razones = []
    if pendientes:
        if cuenta.es_auditor:
            razones.append('Las cuentas de auditoría no participan en la votación.')
        elif not cuenta_habilitada:
            razones.append('Tu inscripción aún no está confirmada para votar. Contacta a la organización.')
    return {
        'display_name': cuenta.nombre_visible,
        'completed': not pendientes,
        'can_vote': bool(pendientes) and all(c['can_vote'] for c in pendientes),
        'messages': razones,
        'categories': categorias,
    }


@transaction.atomic
def registrar_papeleta(*, cuenta_id, evento_id, seleccion, clave):
    cuenta = Cuenta.objects.select_for_update(no_key=True).filter(pk=cuenta_id, is_active=True).first()
    if not cuenta:
        raise ErrorVotacion('AUTH_REQUIRED', 'Se requiere una sesión válida.', 401)
    if cuenta.es_auditor:
        raise ErrorVotacion('NOT_ENABLED', 'Las cuentas de auditoría no participan en la votación.', 403)
    eventos = eventos_papeleta(evento_id, bloquear=True)
    if seleccion.keys() != eventos.keys():
        raise ErrorVotacion('INVALID_REQUEST', 'Selecciona un proyecto por cada convocatoria de la papeleta.', 400)
    votos = {v.evento_id: v for v in Voto.objects.filter(cuenta=cuenta, evento__in=eventos.values())}
    # Los votos anteriores (también los emitidos en la interfaz antigua) son inmutables.
    for categoria, evento in eventos.items():
        previo = votos.get(evento.pk)
        if previo and previo.proyecto_id != seleccion[categoria]:
            raise ErrorVotacion('ALREADY_VOTED', 'Ya registraste una elección en esta categoría. No se puede modificar.', 409)
    if len(votos) == len(eventos):
        # Un envío que completó votos anteriores solo genera claves para los nuevos.
        if not any(v.clave_idempotencia == uuid5(clave, str(v.evento_id)) for v in votos.values()):
            raise ErrorVotacion('ALREADY_VOTED', 'Tu votación ya está registrada. Consulta el resumen.', 409)
        return datos_papeleta(cuenta, eventos), False
    if not cuenta.validado:
        raise ErrorVotacion('NOT_ENABLED', 'Tu inscripción aún no está confirmada para votar.', 403)
    proyectos = {p.pk: p for p in Proyecto.objects.select_for_update().filter(pk__in=seleccion.values()).order_by('id')}
    # Se validan todas las elecciones antes de crear cualquier voto.
    for categoria, evento in eventos.items():
        if evento.pk in votos:
            continue
        proyecto = proyectos.get(seleccion[categoria])
        if proyecto is None or proyecto.evento_id != evento.pk or proyecto.estado_publicacion != 'published':
            raise ErrorVotacion('NOT_FOUND', 'El proyecto no corresponde a la categoría seleccionada.', 404)
        if not proyecto.es_elegible:
            raise ErrorVotacion('PROJECT_NOT_ELIGIBLE', 'El proyecto no es elegible para recibir votos.', 422)
    ahora = timezone.now()
    for evento in eventos.values():
        if evento.pk not in votos and evento.estado_votacion(ahora) != 'open':
            raise ErrorVotacion('EVENT_CLOSED', 'La votación no está abierta para todas las categorías pendientes.', 409)
    for categoria, evento in eventos.items():
        if evento.pk not in votos:
            Voto.objects.create(cuenta=cuenta, evento=evento, proyecto=proyectos[seleccion[categoria]], clave_idempotencia=uuid5(clave, str(evento.pk)), registrado_en=ahora, tipo_votante=cuenta.rol)
    return datos_papeleta(cuenta, eventos), True
