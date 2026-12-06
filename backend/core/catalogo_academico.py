"""Catálogo académico de referencia y carga conservadora sobre los modelos existentes."""

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from django.db import transaction
from django.conf import settings

from .models import Carrera, PeriodoAcademico, Ramo


RUTA_CATALOGO = Path(__file__).parent / "datos" / "catalogo_academico_demo.json"


def _texto(objeto, campo, maximo=160):
    valor = objeto.get(campo)
    if (
        not isinstance(valor, str)
        or not valor.strip()
        or valor != valor.strip()
        or len(valor) > maximo
    ):
        raise ValueError(f"{campo}: se requiere texto sin espacios exteriores, de 1 a {maximo} caracteres.")
    return valor


def _codigo(objeto, campo):
    valor = _texto(objeto, campo, 40)
    if not re.fullmatch(r"[A-Z0-9_-]+", valor):
        raise ValueError(f"{campo}: el código interno solo admite mayúsculas, números, guion y guion bajo.")
    return valor


def _objeto_sin_claves_repetidas(pares):
    objeto = {}
    for clave, valor in pares:
        if clave in objeto:
            raise ValueError(f"El JSON repite la clave {clave}.")
        objeto[clave] = valor
    return objeto


def leer_catalogo(ruta=RUTA_CATALOGO):
    with Path(ruta).open(encoding="utf-8") as archivo:
        catalogo = json.load(archivo, object_pairs_hook=_objeto_sin_claves_repetidas)
    validar_catalogo(catalogo)
    return catalogo


def validar_catalogo(catalogo):
    if (
        not isinstance(catalogo, dict)
        or type(catalogo.get("schema_version")) is not int
        or catalogo["schema_version"] != 1
    ):
        raise ValueError("Se requiere un catálogo con schema_version 1.")
    cobertura = catalogo.get("coverage")
    fuentes = catalogo.get("sources")
    carrera = catalogo.get("career")
    ramos = catalogo.get("courses")
    if not all(isinstance(valor, dict) and valor for valor in (cobertura, fuentes, carrera)):
        raise ValueError("coverage, sources y career deben ser objetos no vacíos.")
    if not isinstance(ramos, list) or not ramos:
        raise ValueError("courses debe contener al menos un ramo contrastado.")

    for campo in ("campus", "study_mode", "selection_notice"):
        _texto(cobertura, campo, 1000)
    _texto(cobertura, "plan_reference", 2000)
    if (
        cobertura.get("code_origin") != "internal"
        or cobertura.get("selection_basis") != "student_declaration"
        or cobertura.get("verifies_enrollment") is not False
    ):
        raise ValueError("El catálogo usa códigos internos y una declaración del estudiante; no verifica matrícula.")
    exclusiones = cobertura.get("exclusions")
    if (
        not isinstance(exclusiones, list)
        or not exclusiones
        or any(not isinstance(e, str) or not e.strip() for e in exclusiones)
    ):
        raise ValueError("coverage.exclusions debe indicar las limitaciones y omisiones.")

    for referencia, fuente in fuentes.items():
        if not isinstance(fuente, dict) or not referencia:
            raise ValueError("Cada fuente debe tener una referencia y un objeto de procedencia.")
        _texto(fuente, "title", 300)
        _texto(fuente, "supports", 1000)
        url = urlsplit(_texto(fuente, "url", 2048))
        dominio = url.hostname or ""
        if (
            url.scheme != "https"
            or not any(dominio == host or dominio.endswith("." + host) for host in settings.ACADEMIC_SOURCE_HOSTS)
            or url.username is not None
            or url.password is not None
        ):
            raise ValueError(f"{referencia}: se requiere una URL HTTPS de un dominio académico permitido.")
        fecha = _texto(fuente, "consulted_on", 10)
        try:
            if date.fromisoformat(fecha).isoformat() != fecha:
                raise ValueError
        except ValueError as error:
            raise ValueError(f"{referencia}: consulted_on debe usar una fecha válida AAAA-MM-DD.") from error

    codigo_carrera = _codigo(carrera, "code")
    _texto(carrera, "name")
    referencia_carrera = carrera.get("source_id")
    referencia_plan = cobertura.get("plan_source_id")
    if (
        not isinstance(referencia_carrera, str)
        or referencia_carrera not in fuentes
        or not isinstance(referencia_plan, str)
        or referencia_plan not in fuentes
    ):
        raise ValueError("La carrera y el plan deben remitir a una fuente incluida en sources.")
    codigos = set()
    for ramo in ramos:
        if not isinstance(ramo, dict):
            raise ValueError("Cada ramo debe ser un objeto.")
        codigo = _codigo(ramo, "code")
        _texto(ramo, "name")
        if codigo in codigos:
            raise ValueError(f"Código de ramo repetido: {codigo}.")
        codigos.add(codigo)
        if ramo.get("career_code") != codigo_carrera:
            raise ValueError(f"{codigo}: el ramo no pertenece a la carrera del catálogo.")
        if ramo.get("source_id") != cobertura["plan_source_id"]:
            raise ValueError(f"{codigo}: falta la fuente del plan consultado o se están mezclando planes.")
        semestre = ramo.get("curricular_semester")
        pagina = ramo.get("source_page")
        if type(semestre) is not int or not 1 <= semestre <= 11:
            raise ValueError(f"{codigo}: el semestre curricular debe estar entre 1 y 11.")
        if type(pagina) is not int or pagina < 1:
            raise ValueError(f"{codigo}: falta una página válida de la fuente.")


def _obtener_registro(modelo, claves, nombre, *, simular, comprobar_nombre=True):
    if simular:
        registro = modelo.objects.filter(**claves).first()
        creado = registro is None
        if creado:
            registro = modelo(**claves, nombre=nombre)
    else:
        registro, creado = modelo.objects.select_for_update().get_or_create(
            **claves, defaults={"nombre": nombre}
        )
    if not creado and comprobar_nombre and registro.nombre != nombre:
        raise ValueError(
            f"{modelo.__name__} {claves['codigo']}: el nombre existente difiere del catálogo. "
            "Revise la correspondencia sin borrar ni reemplazar registros relacionados."
        )
    return registro, creado


def cargar_catalogo(catalogo, codigo_periodo, nombre_periodo=None, *, simular=False):
    validar_catalogo(catalogo)
    if not isinstance(codigo_periodo, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", codigo_periodo):
        raise ValueError("El código del período debe tener de 1 a 40 letras, números, guiones o guiones bajos.")
    if nombre_periodo is not None:
        _texto({"nombre_periodo": nombre_periodo}, "nombre_periodo")

    with transaction.atomic():
        if nombre_periodo is None and not PeriodoAcademico.objects.filter(codigo=codigo_periodo).exists():
            raise ValueError("El período no existe. Indique --nombre-periodo para crearlo expresamente.")
        periodo, periodo_creado = _obtener_registro(
            PeriodoAcademico,
            {"codigo": codigo_periodo},
            nombre_periodo or codigo_periodo,
            simular=simular,
            comprobar_nombre=False,
        )
        carrera, carrera_creada = _obtener_registro(
            Carrera,
            {"codigo": catalogo["career"]["code"]},
            catalogo["career"]["name"],
            simular=simular,
        )
        nuevos = 0
        for ramo in catalogo["courses"]:
            _, creado = _obtener_registro(
                Ramo,
                {"carrera_id": carrera.pk, "periodo_academico_id": periodo.pk, "codigo": ramo["code"]},
                ramo["name"],
                simular=simular,
            )
            nuevos += creado
        return {
            "periodo": periodo.codigo,
            "periodo_creado": periodo_creado,
            "carrera_creada": carrera_creada,
            "ramos_nuevos": nuevos,
            "ramos_existentes": len(catalogo["courses"]) - nuevos,
        }
