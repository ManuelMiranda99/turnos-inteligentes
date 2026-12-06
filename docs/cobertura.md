# Cobertura por sede (F1)

Medición con 200 trabajadores sintéticos (semilla 42, `generador.generar_trabajadores`) por sede, 
rutas por OSRM (OpenStreetMap) y pronóstico del perfil (`seed/`).
Un trabajador cuenta como "cubierto" si al menos un tramo de su ida o vuelta pasa por un corredor medido.
La fracción es la distancia del viaje dentro de corredores (promedio ida/vuelta).

| Sede | % trabajadores con ≥1 tramo cubierto | Fracción media del viaje en corredores | Costo total mes (Q) | Corredor que más aporta (% del costo) |
|---|---:|---:|---:|---|
| Ficticia Villa Nueva | 71.0% (142/200) | 52.1% | 6329 | c3_aguilar_batres (78%) |
| Ficticia Trébol **(demo)** | 71.0% (142/200) | 49.0% | 33532 | c2_ces (45%) |
| Ficticia Zona 10 | 66.5% (133/200) | 46.4% | 31971 | c2_ces (46%) |
| Ficticia Zona 12 | 59.5% (119/200) | 31.2% | 24282 | c2_ces (61%) |
| Ficticia Zona 18 **(baja cobertura)** | 58.5% (117/200) | 27.9% | 16506 | c3_aguilar_batres (34%) |

## Reparto por corredor (% del costo con cobertura)

- **Ficticia Villa Nueva**: c3_aguilar_batres: 78%, c2_ces: 13%, c1_roosevelt: 4%, c4_petapa: 4%, c5_ca9_norte: 1%
- **Ficticia Trébol**: c2_ces: 45%, c1_roosevelt: 30%, c3_aguilar_batres: 17%, c4_petapa: 8%, c5_ca9_norte: 1%
- **Ficticia Zona 10**: c2_ces: 46%, c1_roosevelt: 32%, c3_aguilar_batres: 14%, c4_petapa: 6%, c5_ca9_norte: 1%
- **Ficticia Zona 12**: c2_ces: 61%, c3_aguilar_batres: 15%, c4_petapa: 12%, c1_roosevelt: 11%, c5_ca9_norte: 1%
- **Ficticia Zona 18**: c3_aguilar_batres: 34%, c1_roosevelt: 27%, c2_ces: 22%, c4_petapa: 16%, c5_ca9_norte: 0%

## Elección

- **Sede demo:** Ficticia Trébol (criterio: mayor costo total mensual entre las sedes con ≥40% de trabajadores cubiertos; Q33532/mes, 71.0% de trabajadores, 49.0% de la distancia).
- **Sede con poca cobertura (para mostrar la limitación):** Ficticia Zona 18.

> Nota: la cobertura depende de que los corredores medidos (Roosevelt, C. a El Salvador, Aguilar Batres, Petapa, CA-9 Norte)
> coincidan con las rutas reales desde cada zona residencial. Las sedes son ficticias (D-01).
> Rutas calculadas con OSRM sobre OpenStreetMap (© OpenStreetMap contributors, ODbL).

## Geometría de corredores (T3)

Generada con `scripts/construir_geometria.py` (OSRM + OpenStreetMap) a partir de `config/corredores_semillas.yaml`.

| Corredor | Distancia limpia (km) | Puntos | Nota |
|---|---:|---:|---|
| c1_roosevelt | 5.66 | 183 | Mixco → Trébol (Calzada Roosevelt); loop final recortado (635 m) |
| c2_ces | 10.65 | 529 | Condado Concepción (km 15.5) → Obelisco; loop final recortado (914 m) |
| c3_aguilar_batres | 8.66 | 244 | Puente Villa Lobos → Trébol; loop final recortado (523 m) |
| c4_petapa | 10.00 | 346 | Villa Hermosa → zona 12 (vía Av. Petapa) |
| c5_ca9_norte | 11.49 | 295 | km 13 Ruta al Atlántico → Puente Belice |

La distancia limpia es la de la polilínea ya sin el loop de retorno que OSRM agregaba al final en
c1, c2 y c3; ese loop hacía que cualquier viaje que terminara cerca del Trébol/Obelisco contara
como paso por Roosevelt (ver calibración T6). El recorte lo aplica `recortar_loop` en
`scripts/construir_geometria.py` (también con `--solo-recortar` sobre un JSON ya generado).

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

Se probaron 60, 90 y 120 m sobre las 400 rutas reales de la demo (`config/rutas_demo.json`):
200 pares ida/vuelta hacia la sede demo (Trébol), con la geometría ya recortada. Se reproduce
con `uv run python scripts/validar_umbral.py`:

| Umbral | Pares con ≥1 tramo | Detecciones |
|---:|---:|---:|
| 60 m | 136/200 | 248 |
| 90 m | 142/200 | 261 |
| 120 m | 142/200 | 261 |

**Decisión:** se mantiene `UMBRAL_M = 120 m`. De 60 a 90 m se recuperan 6 pares y 13 detecciones;
de 90 a 120 m no aparece ninguna detección nueva en estas 400 rutas, así que 120 m conserva el
margen sin sumar falsos positivos observados. La revisión a ojo del mapa de corredores (los 10
tramos sobre el fondo) confirmó que se marcan los corredores correctos, sin calles paralelas
marcadas de más.

**Sentido:** con 120 m hay 117 pares con corredor común entre ida y vuelta; en los 117 la ida sale
`entrada` y la vuelta `salida` (0 invertidos). Lo cubre también la prueba `test_cobertura_sentido`.

> Hallazgo que motivó el recorte: antes de recortar, 120 m generaba 153 detecciones
> `c1_roosevelt_entrada` sobre las 400 rutas (55 tras el recorte). Era el loop final de OSRM de
> c1/c2/c3 (635/914/523 m), no el umbral: tras recortarlo, esas detecciones desaparecen.

## Medición de OSRM (T2)

- `docker compose config --quiet`: OK.
- `osm-descarga` (extracto completo Geofabrik, 125 MB): ~2 min 12 s en esta máquina; `osrm-prep` (extract+partition+customize, MLD): ~1 min 10 s; RAM pico reportada por OSRM: **~376 MB** (extract) / **~273 MB** (customize). `osrm-routed` en reposo: **~277 MB**.
- `curl /route/...` respondió `Ok` (Trébol↔Mixco 9.18 km, 11.1 min). La API en contenedor resolvió una ruta real (`aproximada=False`) contra `http://osrm:5000`.
- Nota: `data/osm/` debe ser escribible por el contenedor de descarga (en Linux puede quedar como root); ver PR.
- Re-verificado en la revisión del PR #8 (Mac arm64 confirmada por Manuel: imagen con arm64, preproceso ~20 s):
  un segundo `docker compose up -d osrm` ya no re-descarga ni re-preprocesa — `osm-descarga` sale si existe
  un extracto y `osrm-prep` sale si existe `/data/guatemala-metro.osrm.cell_metrics`. La descarga desde R2
  se arma por el md5 del `.dvc` (`dvc/files/md5/<2 letras>/<resto>`; verificado HTTP 200, 9,640,778 bytes).
