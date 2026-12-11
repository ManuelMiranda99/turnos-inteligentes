# Hallazgos de las pruebas de integración (10-dic-2026)

Prueba de punta a punta con `docker compose up --build` en `main` (después de #11–#14), en una Mac
con Docker de 8 GB. Se cubrieron la API, `/mcp` (HTTP y el puente `mcp-remote` que usa Claude
Desktop), el agente en vivo con OpenRouter, la web en el navegador y casos límite de la API.

## Lo que funciona

- El compose levanta completo en 75 s (ya con imágenes en caché) y `/salud` responde `ok` con el modelo cargado.
- **Aislamiento (D-19):** otra cuenta, o una petición sin token, recibe 404 en todas las rutas de una empresa
  ajena, tanto por REST como por MCP y en la web. La web también bloquea el open redirect de `?siguiente=`.
- **`/mcp`:** sin token solo lista la demo; con token incluye las empresas del usuario. El puente
  `npx mcp-remote http://localhost:8000/mcp` (el de Claude Desktop) hace initialize, tools/list y
  tools/call sin problema.
- **Agente en vivo sobre empresa propia:** responde con cifras verificadas y conserva el historial. En la
  demo responde desde la caché sin LLM, y esas cifras coinciden con la API actual.
- **Importación de CSV:** rechaza zona desconocida, salario negativo, coordenadas fuera de Guatemala,
  códigos repetidos, archivos que no son UTF-8 y archivos vacíos (todo o nada).
- **Recursos en reposo:** ≈ 2.7 GB de RAM (Airflow 1.56, MLflow 0.86, API 0.17, Postgres 0.06,
  OSRM 0.06, web 0.04). Imágenes: web 0.20 GB, api 0.62 GB, airflow 2.2 GB.

## Hallazgos

### Altos

1. **No hay límite de tamaño de planilla, y una empresa grande satura la API.**
   - `POST /empresas/{id}/datos-prueba` aceptó n = 20 000 y el CSV aceptó 6 000 filas.
   - Con 20 000 trabajadores, el diagnóstico pasó de 5 min. Siguió calculando aunque el cliente ya se había
     desconectado, con la API al 93 % de CPU y la memoria subiendo hasta 3.3 GB; hubo que reiniciar el
     contenedor.
   - Con el compose real (OSRM), el diagnóstico y el optimizador tardan según la planilla:

     | Trabajadores | Diagnóstico | Optimizador |
     |---|---|---|
     | 500 | 19 s | 38 s |
     | 1 000 | 27 s | 78 s |
     | 2 000 | 54 s | 144 s |

   - La web promete "unos 20 segundos". La prueba `test_rendimiento_optimizar_500` (< 5 s) corre sin OSRM, así
     que no lo detecta.
   - Propuesta: un tope (por ejemplo, 1 000) en `datos-prueba` y en el CSV, y en la web avisar el tiempo
     según el tamaño.
2. **El "rango probable" del ahorro a veces no contiene la estimación central.**
   - Ejemplos: Escalonar en la demo da 144.0 h con un rango de 146.4–146.9 h. En una empresa propia, el
     agente dijo "ahorro Q47.61, rango Q56.29–Q67.97".
   - Además, `ahorro_*_p25` es mayor que `ahorro_*_p75`.
   - El rango se calcula como la diferencia entre los costos p25 y p75 del antes y del después; eso no es un
     intervalo del ahorro.
   - Es un riesgo en la defensa: hay que redefinirlo (o mostrarlo ordenado y explicado) en `servicio.py` y en
     la web.
3. **"Nadie empeora" no se cumple en los escenarios predefinidos ni con teletrabajo.**
   - En "Escalonar en 3 turnos", 5 personas de Zona 18 empeoran (de −0.1 a −0.2 h) y 29 cambian de horario
     sin ahorrar nada.
   - En la política propia con "Usar los días de teletrabajo permitidos", cada persona que puede teletrabajar
     sube a su máximo de días aunque no ahorre nada: 12 de los 32 que cambian tienen ahorro 0 o menor que el
     umbral de 30 min.
   - Eso incluye a un área marcada como "conserva su horario": a Ventas le subieron días de casa.
   - El texto de la pantalla dice lo contrario. Hay que ajustar el texto o el comportamiento
     (`_dias_tele_optimizar` en `servicio.py`).

### Medios

4. **`/chat` sobre una empresa ajena o inexistente responde 200 y gasta LLM.**
   - El agente termina con "no encuentro la empresa con id=4, ¿es la demo?".
   - Debería devolver 404 antes de llamar a OpenRouter, como el REST (D-19).
5. **El agente puede inventar cifras con historial largo.**
   - Con deepseek-v4-flash (el modelo del `.env` de Manuel, no el recomendado por D-21), la pregunta
     "¿retraso en la Roosevelt el lunes a las 7?" salió sin llamar herramientas: 27 min inventados contra
     11.8 reales.
   - El validador la marcó `verificada=false` y la web muestra "Sin verificar", así que el sistema lo detecta.
     Aun así, conviene forzar una herramienta cuando la pregunta pide cifras.
6. **El validador acepta coincidencias triviales.** El "3" de "escalonar en 3 turnos" se dio por verificado
   contra `top_trabajadores[5].porcentaje_costo_del_total`. Los enteros pequeños cuentan como "verificados"
   por casualidad.
7. **Una empresa sin planilla no tiene cómo recibirla.** Si se abandona el asistente después del paso 1,
   queda una empresa con 0 trabajadores. Su página dice "carga un CSV desde el asistente de alta", pero no
   hay enlace ni forma de subir o reemplazar la planilla de una empresa existente; solo queda borrarla y
   crearla de nuevo.
8. **No hay forma de borrar la cuenta desde la web.** La API tiene `DELETE /auth/yo`, pero la web no lo
   expone, y la pregunta 13 de `defensa.md` dice "borrar la cuenta borra todo".
9. **La validación del CSV deja pasar datos incoherentes:**
   - hora de entrada fuera de su ventana (10:00 con ventana de 07:00 a 09:00);
   - `dias_teletrabajo_actuales` mayor que `dias_teletrabajo_max`;
   - días de teletrabajo con `puede_teletrabajar = no`;
   - área vacía.
10. **Algunos errores de validación llegan en inglés al usuario.**
    - En el registro, la web muestra "value is not a valid email address: The part after the @-sign is a
      special-use or reserved name…".
    - El CSV devuelve "Input should be greater than 0" y "String should match pattern…" (por ejemplo, con la
      hora `8:00` sin el cero, que es como la escribe Excel).
    - La página 404 es la de Next en inglés.
11. **El experimento `agente` no existe en el MLflow del compose.** D-21 cita corridas (`b91ae1cd…`) que
    solo están en la máquina de quien evaluó. Para mostrarlas en la defensa hay que volver a correr
    `scripts/evaluar_agente.py` (≈ $0.17) contra el MLflow compartido.
12. **Un `.env` viejo sin `JWT_SECRET` impide que la API arranque después de F8.** El `.env` de Manuel no lo
    tenía. Conviene avisar al equipo, o que el arranque lo diga más claro en el README.

### Menores

13. Un token inválido en `/mcp` se trata como anónimo; el REST responde 401.
14. `services/mcp/README.md` todavía dice "F8 (cuentas) aún no está integrada" y "(cuando exista F8)".
15. Sesión vencida o cerrada: `/empresas/{id}` de una empresa propia muestra 404 en vez de pedir que entre.
16. `POST /empresas/{id}/optimizar/propuesta.csv` sin form-data responde 500 en vez de 400.
17. `/auth/token` no limita intentos fallidos: 30 seguidos dan todos 401 sin bloqueo.
18. Formato inconsistente del colchón: "1 min" junto a "1.1 min" y "1.4 min".
19. La respuesta del agente repite "Entendí:": una vez la línea del sistema y otra el texto del LLM.
20. `.test` no se acepta como dominio de correo (email-validator), así que las cuentas de prueba necesitan
    `@ejemplo.com`.
21. La imagen `turnos-inteligentes-ui` (Streamlit, 0.6 GB) queda huérfana en quienes ya tenían el compose
    de antes; se borra con `docker image rm turnos-inteligentes-ui`.

## Pruebas del servidor MCP (agente QA)

Un agente probó las 7 herramientas MCP contra la empresa demo y las comparó con el REST. Sin fallas altas:

- Cifras idénticas entre MCP y REST.
- Totales que cuadran (base − escenario = ahorro, y escalonar + teletrabajo = total).
- "Nadie empeora" en 14 variantes del optimizador.
- Resultados deterministas (mismo md5).
- Aislamiento correcto con ids ajenos, negativos e inexistentes.
- 4 800 consultas al pronóstico sin NaN ni negativos.

Hallazgos nuevos:

22. **Rango del ahorro desordenado:** el contenedor probado corría el código anterior al arreglo del hallazgo 2.
23. **Tiempos:** 10–14 s por escenario u optimización, y 3.4 s por diagnóstico en la demo de 200. `_comparar` recalcula el diagnóstico tres veces. Un cliente MCP con un tiempo de espera de 10 s fallaría.
24. **`consultar_pronostico` con hora mal formada:** `abc`, `7` o `07:00:00` daban error interno o 500. `07:60` y los dígitos árabes se aceptaban.
25. **Pronóstico poco plausible en algunos corredores** (para quien conoce el modelo):
    - `c2_ces` entrada tiene su pico a las 13:00 (36 min).
    - `c5_ca9_norte` salida tiene su pico a las 13:10.
    - Hay 18 saltos de más de 5 min entre franjas de 10 min. Conviene revisarlo antes de la demo.
26. **Cobertura que no cuadra a simple vista:** `n_con_cobertura` incluye a los parciales, así que sumar los tres campos da más que el total.
27. **Escenario sin cambios:** devolvía todo en 0 sin avisar.
28. **Nombre de escenario predefinido:**
    - Distinguía mayúsculas.
    - El error mostraba "404:" y remitía a una ruta REST.
29. **Errores de validación del optimizador por MCP:** llegaban como texto crudo de pydantic, con su URL.
30. **Restricciones y `max_por_franja` imposibles:** son de mejor esfuerzo, se avisan en `advertencias` y la herramienta no lo decía. Con `max_por_franja=1` el resultado es el mismo que sin tope.
31. **Escenarios propios que empeoran a algunos:** p. ej. Administración a las 09:00, −25 h en total, sin advertencia.
32. **El REST ignora en silencio zonas o áreas inexistentes:** p. ej. "Atlantida" o "Marketing". El MCP sí las rechaza.

## Arreglado en la rama `integracion-hallazgos`

Altos y medios:

- 1: tope de 1 000 personas.
- 2 y 22: rango ordenado.
- 3: teletrabajo solo a quien ahorra y nunca a áreas fijas; aviso de quien pierde horas (también cubre 31).
- 4: `/chat` da 404 sin gastar LLM.
- 6: el validador ignora los enteros triviales.
- 7 a 10: la web y el CSV.
- 12: `JWT_SECRET` en el README.

En la web, además: 404 en español, texto "nadie empeora" solo en la política propia y tiempo estimado
según el tamaño.

Menores y del agente QA: 13, 14, 16, 24, 26 (documentado), 27, 28, 29, 30 (documentado) y 32 (advertencia).

Quedan abiertos:

- 5: el agente sin herramientas inventa cifras; la respuesta sale marcada como no verificada.
- 15, 17, 18, 19 y 21.
- 23: caché de rutas por empresa, después de la entrega.
- 25: revisar el modelo.
- 11: falta el experimento `agente` en MLflow.

## Pendiente manual

- **Claude Desktop:** el puente `mcp-remote` ya funciona desde la terminal; falta confirmarlo en la app
  (ver `services/mcp/README.md`). Con Node instalado por nvm, Claude Desktop puede no encontrar `npx`: en ese
  caso, usar la ruta completa de `npx` en `command`.
