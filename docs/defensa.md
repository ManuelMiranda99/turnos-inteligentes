# Preparación de la defensa

Preguntas que el profesor probablemente hará. Cada respuesta se completa cuando la fase indicada termine.
Los tres integrantes deben poder responder todas.

| # | Pregunta | Respuesta (borrador) | Se completa en |
|---|---|---|---|
| 1 | "Esto lo hace Google Maps o Waze." | Ellos responden a qué hora sale **una persona** hoy. Nosotros, qué **política de horarios** adopta una empresa para toda su planilla, con mínimos de presencia por área y teletrabajo, y cuánto ahorra al mes. Es optimización con restricciones, no ruteo. | — |
| 2 | "Es un dashboard con un LLM pegado." | Sin el LLM el producto funciona (API de diagnóstico, optimizador, escenarios). El agente traduce políticas en lenguaje natural a restricciones y no puede inventar cifras (validador). El LLM se eligió con evidencia en MLflow. | F4 |
| 3 | "¿Por qué pagaría una empresa por un costo que asume el trabajador?" | Impuntualidad (días tarde al mes con su horario actual), retención y bienestar; y la política pública de horarios escalonados en discusión. | F0 (D-12), F3 |
| 4 | "Con 3-4 observaciones por franja, ¿el ahorro es real o es ruido?" | Ahorro validado fuera de muestra: optimizamos con semanas 1-3 y medimos en la semana 4. | F2 |
| 5 | "¿Cuánto del ahorro es escalonamiento y cuánto teletrabajo?" | El diagnóstico los separa. | F3 |
| 6 | "Noviembre es vacaciones escolares: ¿no subestiman el tráfico del resto del año?" | Sí, probablemente; está en limitaciones.md. El producto se recalibra con nuevos datos (pipeline de Airflow). | — |
| 7 | "Si todas las empresas adoptan esto, ¿el pico se mueve?" | Sí; por eso suponemos empresa pequeña (D-05). Dar la cifra: autos de la empresa vs. flujo del corredor en hora pico. | F3 |
| 8 | "¿Para qué Airflow si los datos ya no cambian?" | El DAG es el pipeline reproducible exportar → suavizar → evaluar → registrar; con datos nuevos se reentrena solo. | F5 |
| 9 | "¿Los términos de Google permiten publicar esto?" | Uso académico; solo publicamos estadísticos agregados con n ≥ 3, sin respuestas ni geometría de Google. Rutas y geometría con OpenStreetMap. | — |
| 10 | "¿Qué pasa con una empresa cuyos trabajadores no usan ningún corredor?" | El sistema lo dice: muestra la cobertura y no inventa el costo (D-04). | F1 |
| 11 | "¿Por qué ese modelo de LLM y no otro?" | Tabla de MLflow: exactitud de cifras, uso de herramientas, latencia, costo por consulta. | F4 |
| 12 | "¿Por qué ese estimador del retraso?" | Backtesting en MLflow con el error del costo mensual, no solo el MAE. | F2 |
| 13 | "¿Cómo protegen los datos de los trabajadores?" | Sin nombres (solo código), coordenadas redondeadas a ~100 m, cada empresa aislada (otro usuario recibe 404), contraseñas con bcrypt, borrar la cuenta borra todo. | F8 |
| 14 | "¿Para qué DVC y R2 si el dataset es pequeño?" | Lo que crece es el extracto de OSM y los modelos; DVC los versiona en R2 y `dvc repro` reproduce el modelo. La demo no depende de R2 (copia en `seed/`). | F5 |

## Contexto útil para el pitch

- Hay iniciativas de horarios escalonados en el Congreso y la Presidencia evaluó una propuesta para el
  sector público ([Emisoras Unidas, sep-2026](https://emisorasunidas.com/nacional/2026/09/14/iniciativas-horarios-escalonados-el-trafico-guatemala/),
  [La Hora, feb-2026](https://lahora.gt/nacionales/kjordan/2026/02/24/presidencia-evalua-propuesta-de-horarios-escalonados-para-el-sector-publico-que-busca-aliviar-el-trafico/)).
- Los programas de horario variable redujeron 10–20 % las llegadas en hora pico, según la
  participación ([TRB Special Report 172](https://onlinepubs.trb.org/Onlinepubs/sr/sr172/172-020.pdf)).
- Fecamco describe el tráfico como un "costo oculto" para las empresas centroamericanas
  ([El Mundo](https://diario.elmundo.sv/economia/el-trafico-reduce-productividad-de-empresas-centroamericanas-revela-estudio-de-fecamco)).
- Evitar cifras nacionales poco verosímiles (p. ej. "1,300 horas al año"): usar la cifra propia de la empresa demo.

Fuentes encontradas por el agente defensor el 3-dic; verificar antes de citarlas en la presentación.
