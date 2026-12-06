"""Endpoint público de salud: /api/health/.

Lo usa el smoke test del deploy (solo mira el código HTTP) y sirve para ver de un
vistazo qué versión está desplegada. Es público: no incluye versiones de software,
nombres internos ni mensajes de error.
"""
import os
import time
from datetime import datetime, timezone

from django.db import connection
from django.http import JsonResponse

from config import INICIO_PROCESO



def _iso(fecha):
    return fecha.isoformat(timespec='seconds').replace('+00:00', 'Z')


def health(request):
    inicio_consulta = time.perf_counter()
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        base_ok = True
    except Exception:
        base_ok = False
    latencia_ms = round((time.perf_counter() - inicio_consulta) * 1000, 1)

    cuerpo = {
        'status': 'ok' if base_ok else 'error',
        'checks': {
            'api': 'ok',
            'database': 'ok' if base_ok else 'unavailable',
        },
        'database_ms': latencia_ms if base_ok else None,
        'commit': os.environ.get('GIT_SHA') or 'desconocido',
        'started_at': _iso(INICIO_PROCESO),
        'time': _iso(datetime.now(timezone.utc)),
    }
    respuesta = JsonResponse(cuerpo, status=200 if base_ok else 503)
    respuesta['Cache-Control'] = 'no-store'
    return respuesta
