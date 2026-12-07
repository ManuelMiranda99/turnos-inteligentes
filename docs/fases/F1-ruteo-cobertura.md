# F1 · Ruteo real y cobertura por coordenadas

| | |
|---|---|
| **Dueño** | A |
| **Fechas** | jueves 4 – sábado 6 |
| **Depende de** | F0 |
| **Paralelo con** | F2 (B) y F8 (C) |
| **Desbloquea** | F3 (usa la hora de llegada a cada corredor), F4 (herramientas) |
| **Decisiones a cerrar** | D-04 (5-dic), D-13 (reemplazo) |

## Objetivo

Hoy las rutas son líneas rectas: solo entre 2 y 23 de cada 100 trabajadores "pasan" por un corredor,
según la sede. Ese es el mayor riesgo del producto. Esta fase pone rutas reales por calles
(OpenStreetMap + OSRM, nunca Google, D-02), mide cuánta planilla queda cubierta por los corredores
medidos y elige la sede de la demo con evidencia.

## Antes de empezar

- Leer `services/api/app/dominio/rutas.py`, `cobertura.py` y `diagnostico.py`.
- Constantes actuales: `UMBRAL_M = 120` (distancia máxima de un punto de la ruta al corredor),
  `FRACCION_MINIMA = 0.15` (menos que eso es "solo cruza"), `VELOCIDAD_APROX_KMH = 30`.
- `rutas.obtener_ruta(origen, destino)` ya llama a OSRM si `OSRM_URL` tiene valor: lo que falta es
  levantar OSRM, la geometría real de los corredores y la hora de llegada a cada uno.

## Tareas

### 1. Extracto de OpenStreetMap recortado (día 4)

`scripts/preparar_osm.sh`:

Todo en el contenedor `herramientas` (trae curl y osmium; mismos comandos en Windows, Mac y Linux).
Abreviatura: `H` = `docker compose --profile herramientas run --rm herramientas`.

1. Descargar el extracto de Guatemala de Geofabrik:
   ```bash
   H curl -L -o data/osm/guatemala-latest.osm.pbf https://download.geofabrik.de/central-america/guatemala-latest.osm.pbf
   ```
2. Recortarlo al área metropolitana (caja aprox. lon −90.75 a −90.35, lat 14.45 a 14.80; ajustar para que
   entren Mixco, Villa Nueva, San Miguel Petapa y Carretera a El Salvador). Meta: 10–20 MB.
   ```bash
   H osmium extract -b -90.75,14.45,-90.35,14.80 data/osm/guatemala-latest.osm.pbf -o data/osm/guatemala-metro.osm.pbf
   ```
   El script `scripts/preparar_osm.sh` deja estos dos pasos en un solo comando (`H bash scripts/preparar_osm.sh`).
3. Versionarlo con DVC en R2, no en git: `H dvc add data/osm/guatemala-metro.osm.pbf` y `H dvc push`.
4. Atribución en el README y en `data/README.md`: "© OpenStreetMap contributors, ODbL".

### 2. OSRM en el compose (día 4)

Descomentar y completar los servicios en `docker-compose.yml`:

- `osm-descarga` (imagen `curlimages/curl`): si ya existe un extracto descargado, no baja nada.
  Si no, lo baja de `${DATOS_URL_PUBLICA}` (URL pública de R2; el objeto de DVC se pide por su md5:
  `dvc/files/md5/<2 letras>/<resto>`, leído del `.dvc` montado) y, si no hay URL, del extracto
  completo de Geofabrik. Así el profesor no necesita osmium ni DVC.
- `osrm-prep` (imagen `ghcr.io/project-osrm/osrm-backend:v5.27.1`): corre una vez
  `osrm-extract -p /opt/car.lua`, `osrm-partition` y `osrm-customize` sobre un volumen `osrm-datos`.
  Si ya existe `/data/guatemala-metro.osrm.cell_metrics` (marcador del preproceso MLD en OSRM 5.27,
  que no deja el archivo base `.osrm`), termina sin hacer nada.
- `osrm`: `osrm-routed --algorithm mld /data/guatemala-metro.osrm`, puerto interno 5000, con
  `depends_on: osrm-prep: condition: service_completed_successfully`.
- `api`: `OSRM_URL=http://osrm:5000` en el `environment` y `depends_on: osrm: condition: service_started`.

Verificar:
- Que funcione en las tres plataformas del equipo: la imagen debe tener amd64 (Windows/Linux) y arm64
  (Mac con Apple Silicon). Si falta arm64, `platform: linux/amd64` y medir cuánto tarda en Mac.
- Cuánto tarda `osrm-prep` la primera vez y cuánta RAM usa (anotarlo en el README).
- `curl "http://localhost:5000/route/v1/driving/-90.5329,14.6131;-90.6000,14.6300?overview=false"`
  (exponer el puerto solo para probar).

### 3. Geometría real de los corredores (día 5)

`scripts/construir_geometria.py`:
- Para cada corredor de `config/corredores_semillas.yaml` y cada sentido, pedir a OSRM la ruta
  origen → vía → destino y guardar la polilínea en `config/corredores_geometria.json`
  (`cobertura.corredores()` ya lo carga si existe).
- Comparar su longitud con la del corredor medido en el proyecto de tráfico. Si difiere más de 10 %,
  ajustar la semilla (puntos de vía) hasta que coincida. Dejar la tabla en `docs/cobertura.md`.
- Dibujar los 10 tramos sobre un mapa (folium, HTML en `docs/`) y revisarlos a ojo.

### 4. Hora de llegada a cada corredor (día 5, reemplaza D-13)

Hoy el retraso de toda la ruta se consulta a la hora de salida de casa. Cambiar a:

1. En `cobertura.tramos_en_ruta`, devolver para cada `Tramo` también el índice del primer punto de la
   ruta que cae en el corredor (`idx_inicio`).
2. Con la duración libre de OSRM por segmento (`annotations=duration` en la petición) calcular el
   tiempo libre acumulado hasta `idx_inicio`: `offset_libre_s`.
3. En `diagnostico._retraso_s`, consultar cada tramo en `minuto_salida + offset_libre_s/60 + retraso_acumulado/60`,
   en orden de aparición. Así un trabajador de Villa Nueva que entra a Roosevelt 35 minutos después
   de salir usa el retraso de esa hora.
4. Prueba nueva: la misma ruta con salida a las 06:00 y a las 06:40 debe consultar franjas distintas
   en el segundo corredor.

### 5. Cobertura por coordenadas (día 5–6)

`scripts/medir_cobertura.py`: para cada sede de `config/empresas_prueba.yaml`, 200 trabajadores de
prueba (semilla 42) y calcular:
- % de trabajadores con al menos un tramo cubierto.
- Fracción media del viaje (en distancia) dentro de corredores.
- % del costo que viene de cada corredor.

Escribir la tabla en `docs/cobertura.md`. Con ella:
- **Elegir la sede de la demo**: la de mayor costo total mensual entre las sedes con ≥40% de
  trabajadores cubiertos (criterio fijado en la revisión del PR #8; el de "mayor cobertura" a
  secas elegía Villa Nueva por distancia, pero Trébol aporta ~5× más costo y pasa por los 5 corredores).
- Elegir una segunda sede **con poca cobertura** para mostrar la limitación de cobertura.
- Si ninguna sede supera 40 % de cobertura, mover sedes de prueba o agregar una nueva donde converjan
  más corredores. Es válido: las sedes son ficticias (instrucción del 3-dic).

### 6. Calibrar umbral y sentido (día 6)

- Revisar 5 rutas a mano en el mapa. Con 120 m una ruta por una calle paralela puede contar como
  corredor. Probar 60, 90 y 120 m y quedarse con el que no marque falsos positivos en las 5.
- Sentido: hoy `entrada` si los índices del corredor crecen a lo largo de la ruta. Verificar con una
  ruta de ida y su vuelta que salga `entrada` y `salida`.
- Actualizar `UMBRAL_M` y las pruebas de `test_dominio.py`.

### 7. Caché de rutas para la demo (día 6)

`config/rutas_demo.json`: rutas ya calculadas para la empresa de la demo (sede + semilla fija).
`rutas.obtener_ruta` lo consulta antes de llamar a OSRM. Así la demo no depende de OSRM en vivo y
responde en menos de 5 s con 200 trabajadores.

### 8. D-04 · tramos fuera de corredores (decidir el 5-dic)

Hoy un tramo sin corredor medido suma 0. Proponer y escribir en decisiones.md una de dos:
- **Solo "medido"** (cota inferior; lo actual).
- **"Medido" + "extrapolado"**: para el tramo no cubierto, índice de congestión del corredor más cercano
  a esa hora × tiempo libre del tramo. Mostrar las dos cifras siempre separadas, nunca sumadas sin aviso.

Recomendación: mostrar las dos, con la extrapolada en gris y explicada en limitaciones.md.

## Contrato que entregas

- `rutas.obtener_ruta` devuelve `Ruta` con `aproximada=False` y duraciones por segmento.
- `cobertura.tramos_en_ruta` devuelve `Tramo(route_id, fraccion, idx_inicio, offset_libre_s)`.
- `config/corredores_geometria.json` y `config/rutas_demo.json` versionados en git (son pequeños).

## Pruebas

- Sentido correcto ida/vuelta con geometría real.
- Hora de llegada al segundo corredor distinta según la hora de salida.
- Una ruta lejana a todos los corredores no tiene tramos.
- Con OSRM en el compose, la API arranca sin la advertencia de "rutas en línea recta".

## Progreso

Lo actualiza quien trabaja la fase (o la skill `fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [x] 1. Extracto de OpenStreetMap recortado (día 4)
- [x] 2. OSRM en el compose (día 4) (verificado en Linux x86_64 y Mac arm64, confirmado por Manuel en la revisión del PR #8: la imagen trae arm64 y el preproceso tarda ~20 s; falta confirmar Windows)
- [x] 3. Geometría real de los corredores (día 5) (`scripts/construir_geometria.py` + `config/corredores_geometria.json` generados con OSRM; loops finales recortados (c1 635 m, c2 914 m, c3 523 m); mapa con los 10 tramos (ida/vuelta) en `docs/corredores_mapa.html`, revisado a ojo. Longitudes comparadas con el proyecto de tráfico en `docs/cobertura.md`: c1, c3, c4 y c5 dentro de ±7 %; c2 queda 25 % más corto porque la ruta medida se desvía de la carretera. No se ajusta la semilla y se declara en `docs/limitaciones.md` (punto 14))
- [x] 4. Hora de llegada a cada corredor (día 5, reemplaza D-13) (en producción vía `preparar_viaje`, que ya pasa la `Ruta` completa y no solo sus puntos; prueba `test_preparar_viaje_usa_duraciones_de_osrm`)
- [x] 5. Cobertura por coordenadas (día 5–6) (tabla completa regenerada en la revisión del PR #8; sede demo = mayor costo entre las de ≥40% de cobertura → Trébol, Q33,532/mes)
- [x] 6. Calibrar umbral y sentido (día 6) (probados 60/90/120 m sobre las 400 rutas reales de la demo con `scripts/validar_umbral.py`; se mantiene 120 m. Sentido ida/vuelta consistente en 117/117 pares con corredor común y revisión a ojo del mapa confirmada: se marcan los corredores correctos)
- [x] 7. Caché de rutas para la demo (día 6)
- [x] 8. D-04 · tramos fuera de corredores (decidir el 5-dic)

## Terminado cuando

- [x] OSRM en el compose y la API lo usa (sin advertencia de línea recta). (verificado en Linux x86_64 y Mac arm64; falta confirmar Windows)
- [x] `docs/cobertura.md` con tabla por sede y la sede de la demo elegida.
- [x] Hora de llegada a cada corredor implementada y probada.
- [x] D-04 escrita; D-13 marcada como reemplazada.
- [x] Caché de rutas de la demo.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| OSRM no corre bien en arm64 o tarda demasiado | Usar solo `config/rutas_demo.json` precalculado en una máquina que sí corra OSRM; el resto, línea recta con factor de sinuosidad calibrado con esas rutas |
| La cobertura sale muy baja en todas las sedes | Elegir sedes donde convergen corredores (son ficticias) y declarar la limitación con la cifra |
| El extracto recortado deja fuera calles necesarias | Ampliar la caja; el costo es solo tamaño |

## Preguntas de la defensa sobre esta fase

- ¿Por qué no usar Google para las rutas? → Términos de uso y costo; OSM es abierto y reproducible.
- ¿Cómo saben que un trabajador pasa por Roosevelt? → Distancia de la ruta al corredor < umbral, calibrado con las 400 rutas reales de la demo y revisión a ojo del mapa (T6).
- ¿Qué pasa con quien no pasa por ningún corredor? → El sistema lo dice y no inventa el costo (D-04).
