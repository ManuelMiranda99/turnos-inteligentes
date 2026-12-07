# data/

No se versiona con git (salvo este archivo y el CSV de ejemplo).

| Ruta | Qué es | Cómo se obtiene |
|---|---|---|
| `agregados/perfil_retraso.parquet` | Retraso medio y percentiles por corredor-sentido × día × franja de 10 min | `scripts/exportar_agregados.py` (F5 lo versiona con DVC) |
| `agregados/pronostico_modelo.parquet` | Igual, pero con el pronóstico del modelo campeón | F2 |
| `osrm/` | Mapa de Guatemala (OpenStreetMap) preprocesado para OSRM | F1, con `scripts/preparar_osm.sh` y DVC |

**Nunca** se guardan aquí respuestas crudas de Google: solo estadísticos agregados.

La geometría de los corredores y las rutas usan datos de
[OpenStreetMap](https://www.openstreetmap.org/copyright): **© OpenStreetMap contributors, ODbL**.

