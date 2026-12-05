# Cobertura por sede (F1)

Medición con 200 trabajadores sintéticos (semilla 42, `generador.generar_trabajadores`) por sede, 
rutas por OSRM (OpenStreetMap) y pronóstico del perfil (`seed/`).
Un trabajador cuenta como "cubierto" si al menos un tramo de su ida o vuelta pasa por un corredor medido.
La fracción es la distancia del viaje dentro de corredores (promedio ida/vuelta).

| Sede | % trabajadores con ≥1 tramo cubierto | Fracción media del viaje en corredores | Costo total mes (Q) | Corredor que más aporta (% del costo) |
|---|---:|---:|---:|---|
| Ficticia Trébol **(demo)** | 80.5% (161/200) | 53.5% | 34625 | c2_ces (41%) |
| Ficticia Villa Nueva | 71.0% (142/200) | 48.8% | 6228 | c3_aguilar_batres (77%) |
| Ficticia Zona 10 | 67.0% (134/200) | 45.7% | 31367 | c2_ces (45%) |
| Ficticia Zona 12 | 59.5% (119/200) | 30.2% | 23998 | c2_ces (63%) |
| Ficticia Zona 18 **(baja cobertura)** | 57.5% (115/200) | 25.8% | 15514 | c3_aguilar_batres (34%) |

## Reparto por corredor (% del costo con cobertura)

- **Ficticia Trébol**: c2_ces: 41%, c1_roosevelt: 36%, c3_aguilar_batres: 15%, c4_petapa: 7%, c5_ca9_norte: 1%
- **Ficticia Villa Nueva**: c3_aguilar_batres: 77%, c2_ces: 15%, c1_roosevelt: 4%, c4_petapa: 4%, c5_ca9_norte: 1%
- **Ficticia Zona 10**: c2_ces: 45%, c1_roosevelt: 33%, c3_aguilar_batres: 15%, c4_petapa: 7%, c5_ca9_norte: 1%
- **Ficticia Zona 12**: c2_ces: 63%, c3_aguilar_batres: 14%, c4_petapa: 12%, c1_roosevelt: 10%, c5_ca9_norte: 1%
- **Ficticia Zona 18**: c3_aguilar_batres: 34%, c1_roosevelt: 25%, c2_ces: 22%, c4_petapa: 18%, c5_ca9_norte: 0%

## Elección

- **Sede demo:** Ficticia Trébol (mayor cobertura: 80.5% de trabajadores, 53.5% de la distancia).
- **Sede con poca cobertura (para mostrar la limitación):** Ficticia Zona 18.

> Nota: la cobertura depende de que los corredores medidos (Roosevelt, C. a El Salvador, Aguilar Batres, Petapa, CA-9 Norte)
> coincidan con las rutas reales desde cada zona residencial. Las sedes son ficticias (D-01).
> Rutas calculadas con OSRM sobre OpenStreetMap (© OpenStreetMap contributors, ODbL).

## Geometría de corredores (T3)

Generada con `scripts/construir_geometria.py` (OSRM + OpenStreetMap) a partir de `config/corredores_semillas.yaml`.

| Corredor | Distancia OSRM (km) | Puntos | Nota |
|---|---:|---:|---|
| c1_roosevelt | 6.29 | 212 | Mixco → Trébol (Calzada Roosevelt) |
| c2_ces | 11.55 | 567 | Condado Concepción (km 15.5) → Obelisco |
| c3_aguilar_batres | 9.16 | 266 | Puente Villa Lobos → Trébol |
| c4_petapa | 9.96 | 346 | Villa Hermosa → zona 12 (vía Av. Petapa) |
| c5_ca9_norte | 11.48 | 295 | km 13 Ruta al Atlántico → Puente Belice |

La comparación con la longitud medida en el proyecto de tráfico queda pendiente de confirmación con los datos del proyecto
(las semillas se eligieron por coordenadas en el mapa; si difiere >10% hay que ajustar los puntos de vía). Revisar a ojo en
`docs/corredores_mapa.html` antes de congelar; se regenera con `uv run python scripts/mapa_corredores.py`.

El mapa dibuja los **10 tramos** (ida continua y vuelta punteada). El fondo usa teselas de Esri sin llave
por defecto; para CARTO con tu llave, agrégala a `CARTO_API_KEY` en `.env` y genera la copia local
(ignorada por git): `uv run python scripts/mapa_corredores.py --carto` → `docs/corredores_mapa_local.html`.
Nunca pongas la llave en `docs/corredores_mapa.html`, que sí se versiona. No se usan las teselas de
`tile.openstreetmap.org`: al abrir el HTML como `file://` no hay un `Referer` válido y los servidores
voluntarios de OSM responden **403** por su política de uso (https://osm.wiki/Blocked). El ruteo sigue
siendo OSRM sobre datos de OpenStreetMap; solo cambia quién sirve las teselas de fondo de la revisión.


## Calibración de umbral (T6)

Se probaron 60, 90 y 120 m sobre 5 rutas reales (OSRM) hacia la sede demo (Trébol), una por zona:

| Zona (origen) | 60 m | 90 m | 120 m |
|---|---|---|---|
| Zona 11 (3.2 km) | sin tramo | sin tramo | c3_aguilar_batres 0.175 (entra) |
| Mixco (10.7 km) | c1_roosevelt 0.921 | c1_roosevelt 0.935 | c1_roosevelt 0.949 |
| Zona 18 (12.5 km) | c5_ca9_norte 0.336 | c5_ca9_norte 0.336 | c5_ca9_norte 0.346 |
| Villa Nueva (13.0 km) | c3_aguilar_batres 0.919 | c3_aguilar_batres 0.937 | c3_aguilar_batres 0.965 |
| San Miguel Petapa (12.2 km) | c4_petapa 0.967 | c4_petapa 0.967 | c4_petapa 0.970 |

**Decisión:** se mantiene `UMBRAL_M = 120 m`. Con 60/90 m se pierden rutas que sí usan el corredor (Zona 11/Mixco/Villa Nueva
bajan fracción o desaparecen); 120 m recupera esos casos sin introducir falsos positivos evidentes en estas 5 rutas. El sentido
(ida/vuelta) se verifica por la prueba `test_cobertura_sentido` y por la nueva lógica de pendiente (polyfit) en `cobertura.py`.

## Medición de OSRM (T2)

- `docker compose config --quiet`: OK.
- `osm-descarga` (extracto completo Geofabrik, 125 MB): ~2 min 12 s en esta máquina; `osrm-prep` (extract+partition+customize, MLD): ~1 min 10 s; RAM pico reportada por OSRM: **~376 MB** (extract) / **~273 MB** (customize). `osrm-routed` en reposo: **~277 MB**.
- `curl /route/...` respondió `Ok` (Trébol↔Mixco 9.18 km, 11.1 min). La API en contenedor resolvió una ruta real (`aproximada=False`) contra `http://osrm:5000`.
- Nota: `data/osm/` debe ser escribible por el contenedor de descarga (en Linux puede quedar como root); ver PR.
