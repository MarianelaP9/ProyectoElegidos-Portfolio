"""Listados y votos nominales para el equipo de auditoría de la muestra."""
from io import BytesIO
from zoneinfo import ZoneInfo

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import Cuenta, Evento, PerfilAcademico, Voto
from .servicios_papeleta import CATEGORIAS, CATEGORIAS_BASE, categoria_evento
from .servicios_resultados import calcular_conteos

ZONA = ZoneInfo("America/Santiago")
ROJO = "9C1C13"
TIPOS = {
    Cuenta.Rol.ESTUDIANTE: "Estudiante",
    Cuenta.Rol.CLIENTE: "Invitado",
}


def es_auditor_activo(cuenta):
    return bool(cuenta and cuenta.is_authenticated and cuenta.is_active and cuenta.es_auditor)


def participantes():
    return (
        Cuenta.objects.filter(
            es_auditor=False,
            is_staff=False,
            is_superuser=False,
            rol__in=(Cuenta.Rol.ESTUDIANTE, Cuenta.Rol.CLIENTE),
        )
        .prefetch_related("perfiles_academicos__carrera", "perfiles_academicos__ramo", "perfiles_academicos__periodo_academico")
        .order_by("nombre_visible", "correo")
    )


def eventos_de(clave):
    encontrados = []
    for evento in Evento.objects.filter(estado_publicacion="published").order_by("titulo", "id"):
        if categoria_evento(evento.titulo) == clave:
            encontrados.append(evento)
    return encontrados


def fecha_local(valor):
    if not valor:
        return ""
    return timezone.localtime(valor, ZONA).strftime("%d-%m-%Y %H:%M")


def texto_celda(valor):
    texto = "" if valor is None else str(valor)
    # openpyxl trata un texto que empieza con = como fórmula.
    if texto.startswith("="):
        return "'" + texto
    return texto


def _perfiles(cuenta):
    perfiles = list(cuenta.perfiles_academicos.all())
    confirmados = [perfil for perfil in perfiles if perfil.estado == PerfilAcademico.Estado.CONFIRMADO]
    return confirmados or perfiles


def _unir(cuenta, atributo):
    partes = []
    for perfil in _perfiles(cuenta):
        relacionado = getattr(perfil, atributo)
        if relacionado is not None:
            partes.append(relacionado.nombre)
    return " · ".join(partes)


def filas_estudiantes():
    filas = []
    for cuenta in participantes().filter(rol=Cuenta.Rol.ESTUDIANTE):
        filas.append((
            cuenta.nombre_visible,
            cuenta.correo,
            _unir(cuenta, "carrera"),
            _unir(cuenta, "ramo"),
            _unir(cuenta, "periodo_academico"),
            "Sí" if cuenta.validado else "No",
            "Sí" if cuenta.is_active else "No",
            fecha_local(cuenta.fecha_registro),
        ))
    return filas


def filas_invitados():
    filas = []
    for cuenta in participantes().filter(rol=Cuenta.Rol.CLIENTE):
        filas.append((
            cuenta.nombre_visible,
            cuenta.correo,
            cuenta.telefono,
            cuenta.institucion,
            "Sí" if cuenta.validado else "No",
            "Sí" if cuenta.is_active else "No",
            fecha_local(cuenta.fecha_registro),
        ))
    return filas


def filas_votos(eventos):
    filas = []
    cuentas = list(participantes())
    votos = {
        (voto.evento_id, voto.cuenta_id): voto
        for voto in Voto.objects.filter(evento__in=eventos, cuenta__in=cuentas).select_related("proyecto")
    }
    for evento in eventos:
        for cuenta in cuentas:
            voto = votos.get((evento.pk, cuenta.pk))
            filas.append((
                cuenta.nombre_visible,
                cuenta.correo,
                TIPOS.get(cuenta.rol, cuenta.rol),
                voto.proyecto.titulo if voto else "Sin voto",
                fecha_local(voto.registrado_en) if voto else "",
                "Sí" if cuenta.is_active else "No",
                evento.titulo,
            ))
    return filas


def panel():
    categorias = []
    for clave, etiqueta in CATEGORIAS:
        eventos = []
        for evento in eventos_de(clave):
            conteos = calcular_conteos(evento)
            eventos.append({
                "event_id": str(evento.pk),
                "title": evento.titulo,
                "timezone": evento.zona_horaria,
                "voting_status": evento.estado_votacion(timezone.now()),
                "total_votes": sum(fila["vote_count"] for fila in conteos),
                "calculated_at": timezone.now().isoformat().replace("+00:00", "Z"),
                "results": [
                    {
                        "project_id": fila["project_id"],
                        "title": fila["title"],
                        "vote_count": fila["vote_count"],
                        "rank": fila["rank"],
                    }
                    for fila in conteos
                ],
            })
        if eventos or (clave, etiqueta) in CATEGORIAS_BASE:
            categorias.append({"key": clave, "label": etiqueta, "events": eventos})
    base = participantes()
    return {
        "students_count": base.filter(rol=Cuenta.Rol.ESTUDIANTE).count(),
        "guests_count": base.filter(rol=Cuenta.Rol.CLIENTE).count(),
        "categories": categorias,
    }


def _libro(titulo, nota, encabezados, filas):
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo[:31]
    hoja.sheet_view.showGridLines = False
    hoja["A1"] = texto_celda(titulo)
    hoja["A1"].font = Font(name="Calibri", bold=True, size=16, color=ROJO)
    hoja["A2"] = texto_celda(nota)
    hoja["A2"].font = Font(name="Calibri", size=11, color="59636F")
    hoja.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(encabezados))
    hoja.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(encabezados))
    relleno = PatternFill("solid", fgColor=ROJO)
    letra = Font(name="Calibri", bold=True, color="FFFFFF")
    for columna, encabezado in enumerate(encabezados, start=1):
        celda = hoja.cell(4, columna, texto_celda(encabezado))
        celda.font = letra
        celda.fill = relleno
        celda.alignment = Alignment(vertical="center")
    for indice, fila in enumerate(filas, start=5):
        for columna, valor in enumerate(fila, start=1):
            celda = hoja.cell(indice, columna, texto_celda(valor))
            celda.font = Font(name="Calibri", size=11)
            celda.alignment = Alignment(vertical="center")
        if (indice - 5) % 2 == 1:
            for columna in range(1, len(encabezados) + 1):
                hoja.cell(indice, columna).fill = PatternFill("solid", fgColor="F7F4F2")
    ultima = max(4, 4 + len(filas))
    hoja.freeze_panes = "A5"
    hoja.auto_filter.ref = f"A4:{get_column_letter(len(encabezados))}{max(ultima, 4)}"
    anchos = [18] * len(encabezados)
    for fila in filas:
        for indice, valor in enumerate(fila):
            anchos[indice] = min(48, max(anchos[indice], len(str(valor)) + 2, len(encabezados[indice]) + 2))
    for indice, ancho in enumerate(anchos, start=1):
        hoja.column_dimensions[get_column_letter(indice)].width = ancho
    hoja.row_dimensions[1].height = 24
    hoja.row_dimensions[4].height = 22
    hoja.page_setup.orientation = "landscape"
    hoja.page_setup.fitToPage = True
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    contenido = BytesIO()
    libro.save(contenido)
    return contenido.getvalue()


def respuesta_excel(nombre, titulo, nota, encabezados, filas):
    respuesta = HttpResponse(
        _libro(titulo, nota, encabezados, filas),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    respuesta["Cache-Control"] = "no-store"
    respuesta["Pragma"] = "no-cache"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


def excel_estudiantes():
    filas = filas_estudiantes()
    return respuesta_excel(
        "estudiantes-inscritos.xlsx",
        "Estudiantes inscritos",
        f"{len(filas)} estudiantes · generado el {fecha_local(timezone.now())}",
        ("Nombre", "Correo", "Carrera", "Ramo", "Período", "Validado para votar", "Cuenta activa", "Fecha de inscripción"),
        filas,
    )


def excel_invitados():
    filas = filas_invitados()
    return respuesta_excel(
        "invitados-inscritos.xlsx",
        "Invitados inscritos",
        f"{len(filas)} invitados · generado el {fecha_local(timezone.now())}",
        ("Nombre", "Correo", "Teléfono", "Institución", "Validado para votar", "Cuenta activa", "Fecha de inscripción"),
        filas,
    )


def excel_votos(clave, nombre, titulo):
    eventos = eventos_de(clave)
    if not eventos:
        raise LookupError(clave)
    filas = filas_votos(eventos)
    con_voto = sum(1 for fila in filas if fila[3] != "Sin voto")
    varias = len(eventos) > 1
    encabezados = ["Nombre", "Correo", "Tipo", "Proyecto", "Fecha del voto", "Cuenta activa"]
    if not varias:
        filas = [fila[:6] for fila in filas]
    else:
        encabezados.append("Convocatoria")
    return respuesta_excel(
        nombre,
        titulo,
        f"{con_voto} votos registrados de {len(filas)} inscripciones · generado el {fecha_local(timezone.now())}",
        tuple(encabezados),
        filas,
    )
