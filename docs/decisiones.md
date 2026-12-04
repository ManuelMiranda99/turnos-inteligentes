# Decisiones

Formato: **D-NN · título** — decisión, motivo y estado. Una decisión cambia solo con una entrada nueva.

| ID | Decisión | Motivo | Estado |
|---|---|---|---|
| D-01 | Producto **genérico** para cualquier empresa, con **datos de prueba**; sin relación con SGN Control | Decisión del equipo (3-dic) | Vigente |
| D-02 | El producto **nunca llama a Google**. Rutas con **OSRM + OpenStreetMap** en un contenedor | Términos de Google; demo sin cuotas ni red; "integrar imágenes existentes" | Vigente (OSRM en F1) |
| D-03 | Al repositorio solo van **estadísticos agregados** por corredor-sentido × día × franja con n ≥ 3; nunca respuestas crudas de Google ni su geometría | Términos de Google; repo público | Vigente |
| D-04 | Retraso fuera de los corredores medidos = **0** (desconocido) y se reporta la cobertura | No hay datos; preferimos subestimar a inventar | **Decidir el 5-dic (F1).** Propuesta: reportar dos cifras, "medido" (cota inferior, actual) y "extrapolado" (índice de congestión del corredor más cercano a esa hora × tiempo libre del tramo no cubierto) |
| D-05 | La empresa es **pequeña frente al flujo**: mover sus horarios no cambia el tráfico | Una planilla de 100-1,000 personas no altera un corredor | Vigente, declarar en la defensa |
| D-06 | Tablas con `create_all` al arrancar, sin migraciones | 8 días; esquema pequeño | Vigente |
| D-07 | Interfaz en **Streamlit** (contenedor aparte) | El equipo es de datos; rapidez | Vigente |
| D-08 | **Postgres local** en el compose (no Supabase Cloud) | Un solo comando, sin pausas del plan gratis, funciona offline | Vigente |
| D-09 | **Servidor MCP dentro de la API**, montado en `/mcp` (FastMCP, transporte HTTP). Herramientas definidas una vez en `app/herramientas.py`; el agente las consume vía MCP (`langchain-mcp-adapters`). Ninguna herramienta escribe en la base. Sin token ve solo empresas públicas | Queda disponible para el profesor con el mismo `docker compose up`, sin otro servicio; MCP es parte real del flujo del agente | **Aceptada (3-dic).** Implementa F4. Plan B: segundo servicio `mcp` con la misma imagen |
| D-10 | **Sin escenarios de lluvia** | Datos de noviembre (época seca): no hay variación para estimar su efecto | Vigente |
| D-11 | El recolector se detiene el **4-dic**; Airflow reentrena sobre datos guardados | La entrega es el 11-dic | Vigente |
| D-12 | **Métricas:** (1) el optimizador minimiza **horas** perdidas; (2) titular "X horas al mes devueltas a la planilla" + su valor en Q (50 % del salario por hora + combustible, `config/costo.yaml`); (3) **colchón de salida** = minutos extra para llegar a tiempo 3 de cada 4 días (p75 − media), antes y después | Optimizar Q favorece a quien gana más; las horas no dependen de supuestos de valoración; con n = 3–4 un conteo de "días tarde" no es defendible | **Aceptada (3-dic).** Implementa F3 |
| D-13 | Hora de salida de casa = entrada − tiempo libre − retraso esperado (1 iteración); el retraso de esa franja se aplica a todo el trayecto | Simplicidad | **Reemplazar en F1**: usar la hora estimada de llegada a cada corredor (posición en la ruta + tiempo libre acumulado) |
| D-14 | Pronóstico del esqueleto = **perfil histórico** (media por día y franja). F2 lo reemplaza por el modelo campeón si le gana en backtesting | Sin evidencia no se cambia el modelo | Vigente |
| D-15 | Copia del perfil agregado **versionada en git** (`services/api/seed/`, ~60 KB) y copiada en la imagen; `data/agregados/` tiene prioridad si existe | Sin ella, `docker compose up` en la máquina del profesor no tiene pronóstico (503). DVC no sirve como única fuente: pide credenciales | Vigente (3-dic) |
| D-16 | El optimizador solo mueve a alguien si ahorra al menos `ahorro_minimo_q` (Q5/mes por defecto); en empate conserva la hora actual | Antes movía a 69 de 100 personas, 54 sin ahorro alguno | Vigente (3-dic). **F3 lo pasa a minutos** (`ahorro_minimo_min`, 15 por defecto) por D-20 |
| D-17 | La ocupación del vehículo divide el **combustible**, no el valor del tiempo | El tiempo es de cada persona; el combustible se comparte | Vigente (3-dic) |
| D-18 | **Datos grandes en Cloudflare R2 vía DVC** (remoto S3 `r2` para escribir con llaves; remoto HTTP `r2-publico` de solo lectura por la URL `r2.dev`). Van: extracto de OSM, parquets del modelo, salidas del pipeline. **Nunca** datos crudos de Google (D-03) | Lo que crece (OSM, modelos) no cabe bien en git; R2 no cobra descarga y tiene 10 GB gratis; justifica DVC en la rúbrica. El profesor no necesita R2: `seed/` sigue en git (D-15) | Aceptada (3-dic). Configura F0; usan F1, F2 y F5 |
| D-19 | **Plataforma con cuentas simples:** correo + contraseña (bcrypt), JWT de 8 h, cada empresa pertenece a un usuario; empresas públicas de demo legibles sin cuenta y no modificables; acceso sin permiso = 404 | Convierte la demo en producto (una empresa real se registra y carga su planilla) sin complicar el arranque del profesor ni MCP | Aceptada (3-dic). Implementa F8 |
| D-20 | El objetivo del optimizador está en **horas**; el colchón de salida es desempate; los quetzales solo se reportan | Consecuencia de D-12 | Aceptada (3-dic). Implementa F3 |
