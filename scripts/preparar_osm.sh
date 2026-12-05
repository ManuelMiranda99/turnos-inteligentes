#!/usr/bin/env bash
# Prepara el extracto de OpenStreetMap que usa OSRM (F1).
#
# Corre DENTRO del contenedor `herramientas` (trae curl y osmium), igual en Windows, Mac y Linux:
#   docker compose --profile herramientas run --rm herramientas bash scripts/preparar_osm.sh
#
# Pasos:
#   1. Baja el extracto de Guatemala de Geofabrik (si no está).
#   2. Lo recorta al área metropolitana (caja con Mixco, Villa Nueva, San Miguel Petapa y la
#      Carretera a El Salvador). Meta: 10-20 MB.
#   3. Muestra el resultado con osmium fileinfo.
#
# Después, versionarlo con DVC en R2 (nunca en git):
#   H dvc add data/osm/guatemala-metro.osm.pbf
#   H dvc push
#
# Variables opcionales: OSM_CAJA (bbox), OSM_URL_GEOFABRIK, FORZAR=1 para regenerar el recorte.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"

COMPLETO="${OSM_COMPLETO:-data/osm/guatemala-latest.osm.pbf}"
RECORTADO="${OSM_RECORTADO:-data/osm/guatemala-metro.osm.pbf}"
CAJA="${OSM_CAJA:--90.75,14.45,-90.35,14.80}"
URL="${OSM_URL_GEOFABRIK:-https://download.geofabrik.de/central-america/guatemala-latest.osm.pbf}"

mkdir -p "$(dirname "$COMPLETO")" "$(dirname "$RECORTADO")"

if [[ -s "$COMPLETO" ]]; then
  echo "Ya existe $COMPLETO ($(du -h "$COMPLETO" | cut -f1)); no se vuelve a descargar."
else
  echo "Descargando $URL ..."
  curl -L --fail --progress-bar -o "$COMPLETO.part" "$URL"
  mv "$COMPLETO.part" "$COMPLETO"
fi

if [[ -s "$RECORTADO" && "${FORZAR:-0}" != "1" ]]; then
  echo "Ya existe $RECORTADO ($(du -h "$RECORTADO" | cut -f1)); usa FORZAR=1 para regenerarlo."
else
  echo "Recortando a la caja $CAJA ..."
  osmium extract --overwrite -b "$CAJA" "$COMPLETO" -o "$RECORTADO"
fi

echo
echo "Extracto listo: $RECORTADO ($(du -h "$RECORTADO" | cut -f1))"
osmium fileinfo -e "$RECORTADO" | sed -n '1,12p'
echo
echo "Atribución obligatoria (ODbL) en el README y data/README.md: © OpenStreetMap contributors."
echo "Siguiente paso: dvc add $RECORTADO && dvc push"
