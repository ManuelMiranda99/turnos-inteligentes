FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

COPY services/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/api/app ./app
COPY services/api/seed ./seed
COPY config ./config
# Caché de ejemplos del agente (F4, tarea 7)
COPY evaluacion/cache_ejemplos.json ./evaluacion/cache_ejemplos.json

ENV CONFIG_DIR=/srv/config DATA_DIR=/srv/data
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/salud')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
