FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Archivos estáticos (admin de Django, DRF) servidos por WhiteNoise
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput

# UID fijo 1000: la carpeta de imágenes en la VPS pertenece a ese UID
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /app/media /app/media-privada \
    && touch /app/media-privada/.keep \
    && chown -R appuser /app
USER appuser

EXPOSE 8000

# Aplica migraciones y arranca Gunicorn. Workers: GUNICORN_WORKERS (regla 2 x núcleos + 1;
# en la VPS se define en .env.prod). Sin la variable, 3.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --access-logfile -"]
