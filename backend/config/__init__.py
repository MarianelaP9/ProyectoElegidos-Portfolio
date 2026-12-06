"""Paquete de configuración de Django."""
from datetime import datetime, timezone

# Momento en que arrancó este proceso. Se define aquí porque Gunicorn importa
# config.wsgi (y por lo tanto este paquete) al iniciar cada worker; config.urls,
# en cambio, se carga recién con la primera petición.
INICIO_PROCESO = datetime.now(timezone.utc)
