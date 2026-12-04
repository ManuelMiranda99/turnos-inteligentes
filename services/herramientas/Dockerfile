# Herramientas del equipo (DVC, R2, osmium, scripts de datos) en un contenedor.
# Mismos comandos en Mac, Windows y Linux: no hace falta instalar nada además de Docker.
#   docker compose --profile herramientas run --rm herramientas <comando>
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git osmium-tool curl \
 && rm -rf /var/lib/apt/lists/*

COPY services/herramientas/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# El repo se monta en /repo; git (que usa DVC) necesita confiar en esa carpeta.
RUN git config --system --add safe.directory /repo
WORKDIR /repo
CMD ["bash"]
