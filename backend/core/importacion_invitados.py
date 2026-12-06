from io import BytesIO
import unicodedata

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.core.validators import validate_email
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.comments import Comment

from .models import AuditoriaCuenta, Cuenta, normalizar_identificador
from .servicios_autenticacion import huella_acceso

MAX_BYTES = 2 * 1024 * 1024
MAX_FILAS = 2000
ENCABEZADOS = ("nombre", "correo", "telefono", "institucion")
ENCABEZADOS_AUDITORIA = ("validado para votar", "cuenta activa", "fecha de inscripcion")


def plantilla_invitados_bytes():
    """Cabecera visual de auditoría, con los títulos en la primera fila importable."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Invitados"
    hoja.sheet_view.showGridLines = False
    for indice, titulo in enumerate(("Nombre invitado", "Correo", "Teléfono (opcional)", "Institución"), 1):
        celda = hoja.cell(1, indice, titulo)
        celda.fill = PatternFill("solid", fgColor="9C1C13")
        celda.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        celda.alignment = Alignment(vertical="center")
    hoja["C1"].comment = Comment("Esta columna debe existir, pero sus celdas pueden quedar vacías.", "ProyectoElegidos")
    for columna, ancho in zip("ABCD", (32, 38, 22, 36)):
        hoja.column_dimensions[columna].width = ancho
    hoja.row_dimensions[1].height = 25
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = "A1:D1"
    for fila in range(2, 52):
        for columna in range(1, 5):
            celda = hoja.cell(fila, columna)
            celda.number_format = "@"
            if fila % 2:
                celda.fill = PatternFill("solid", fgColor="F7F4F2")
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def normalizar_encabezado(valor):
    texto = unicodedata.normalize("NFKD", str(valor or "").strip().casefold())
    texto = "".join(letra for letra in texto if not unicodedata.combining(letra))
    texto = " ".join(texto.split())
    return {"nombre invitado": "nombre", "telefono (opcional)": "telefono"}.get(texto, texto)


def leer_planilla(archivo):
    if archivo.size > MAX_BYTES:
        raise ValidationError("El archivo supera el máximo permitido de 2 MB.")
    try:
        libro = load_workbook(BytesIO(archivo.read()), read_only=True, data_only=False)
        hoja = libro.active
        filas = hoja.iter_rows(values_only=False)
        encabezados = tuple(normalizar_encabezado(celda.value) for celda in next(filas, ()))
        inicio = 2
        auditoria = False
        if encabezados[:4] != ENCABEZADOS:
            # Los Excel de Auditoría llevan título, nota y encabezados en la fila 4.
            for _ in range(2):
                next(filas, ())
            encabezados = tuple(normalizar_encabezado(celda.value) for celda in next(filas, ()))
            inicio = 5
            auditoria = encabezados[:4] == ENCABEZADOS and encabezados[4:7] == ENCABEZADOS_AUDITORIA
            if not auditoria:
                raise ValidationError("Use la plantilla de invitados o el Excel de invitados exportado desde Auditoría.")
        elif any(encabezados[4:]):
            raise ValidationError("La primera fila debe tener solo Nombre, Correo, Teléfono e Institución.")
        if auditoria and any(encabezados[7:]):
            raise ValidationError("El Excel de Auditoría tiene columnas inesperadas.")
        registros = []
        duplicados_archivo = 0
        errores = []
        vistos = {}
        for numero, fila in enumerate(filas, start=inicio):
            celdas = list(fila[:4])
            valores = [celda.value for celda in celdas]
            if not any(celda.value not in (None, "") for celda in fila):
                continue
            if len(registros) + duplicados_archivo >= MAX_FILAS:
                raise ValidationError(f"El archivo supera el límite de {MAX_FILAS} invitados.")
            if any(celda.data_type == "f" for celda in fila):
                errores.append(f"Fila {numero}: no se permiten fórmulas.")
                continue
            nombre, correo, telefono, institucion = [str(valor or "").strip() for valor in valores]
            correo = normalizar_identificador(correo)
            if not nombre or len(nombre) > 160:
                errores.append(f"Fila {numero}: el nombre es obligatorio y no debe superar 160 caracteres.")
            try:
                validate_email(correo)
            except ValidationError:
                errores.append(f"Fila {numero}: el correo no es válido.")
            if telefono and len(telefono) > 40:
                errores.append(f"Fila {numero}: el teléfono no debe superar 40 caracteres.")
            if not institucion or len(institucion) > 180:
                errores.append(f"Fila {numero}: la institución es obligatoria y no debe superar 180 caracteres.")
            if not auditoria and any(celda.value not in (None, "") for celda in fila[4:]):
                errores.append(f"Fila {numero}: hay datos fuera de las cuatro columnas permitidas.")
            if len(correo) > 254:
                errores.append(f"Fila {numero}: el correo no debe superar 254 caracteres.")
            registro = {"nombre_visible": nombre, "correo": correo, "telefono": telefono, "institucion": institucion, "fila": numero}
            anterior = vistos.get(correo)
            if anterior:
                if any(anterior[campo] != registro[campo] for campo in ("nombre_visible", "telefono", "institucion")):
                    errores.append(f"Fila {numero}: el correo se repite con datos distintos a la fila {anterior['fila']}.")
                else:
                    duplicados_archivo += 1
                continue
            vistos[correo] = registro
            registros.append(registro)
        if not registros:
            errores.append("El archivo no contiene invitados para importar.")
        existentes = {c.correo: c for c in Cuenta.objects.filter(correo__in=[r["correo"] for r in registros])}
        for registro in registros:
            cuenta = existentes.get(registro["correo"])
            if cuenta and (cuenta.rol != Cuenta.Rol.CLIENTE or cuenta.is_staff or cuenta.is_superuser or cuenta.es_auditor):
                errores.append(f"Fila {registro['fila']}: el correo pertenece a una cuenta que no es de invitado.")
        if errores:
            raise ValidationError(errores)
        libro.close()
        return registros, duplicados_archivo
    except ValidationError:
        raise
    except Exception as error:
        raise ValidationError("No se pudo leer el archivo. Use una planilla Excel .xlsx válida.") from error


def importar_invitados(archivo, *, actor, ip=None):
    registros, duplicados_archivo = leer_planilla(archivo)
    try:
      with transaction.atomic():
        cuentas = []
        omitidos = 0
        for registro in registros:
            existente = Cuenta.objects.filter(correo=registro["correo"]).first()
            if existente:
                if existente.rol != Cuenta.Rol.CLIENTE or existente.is_staff or existente.is_superuser or existente.es_auditor:
                    raise ValidationError(f"Fila {registro['fila']}: el correo pertenece a otra clase de cuenta. Reintente la importación.")
                omitidos += 1
                continue
            cuenta = Cuenta(
                nombre_visible=registro["nombre_visible"], correo=registro["correo"],
                telefono=registro["telefono"], institucion=registro["institucion"],
                rol=Cuenta.Rol.CLIENTE, validado=False, is_active=True,
            )
            cuenta.set_unusable_password()
            cuenta.save(force_insert=True)
            AuditoriaCuenta.objects.create(
                cuenta=cuenta, actor=actor, operacion="invitado_importado_excel",
                detalle={"origen": "carga_excel", "validado": False, "fila": registro["fila"]},
                huella_ip=huella_acceso(str(cuenta.pk), ip),
            )
            cuentas.append(cuenta)
        return {"creados": cuentas, "omitidos": omitidos, "duplicados_archivo": duplicados_archivo}
    except IntegrityError as error:
        raise ValidationError("Otro administrador agregó un correo de la planilla. Vuelva a importar el archivo.") from error
