# Limitaciones (decirlas antes de que las pregunten)

1. **Cobertura parcial.** Solo hay 5 corredores × 2 sentidos (Roosevelt, Carretera a El Salvador,
   Aguilar Batres, Petapa, CA-9 Norte). Los tramos de un viaje fuera de esos corredores no tienen
   pronóstico y su retraso se toma como 0: el costo **subestima**. Cada diagnóstico muestra cuántos
   trabajadores tienen cobertura.
2. **Un mes de datos, días hábiles, 05:00-20:50.** Del 4-nov al 4-dic de 2026 (la copia actual del
   repo llega al 27-nov). Cada combinación día × franja tiene 3-4 observaciones y falta ~11 % de las
   franjas. No hay datos de fines de semana, feriados largos ni diciembre (aguinaldo).
   **Noviembre es temporada de vacaciones escolares** (el ciclo termina en octubre): el perfil
   probablemente **subestima** el tráfico de febrero a octubre.
3. **Sin lluvia.** Noviembre es época seca: no se puede estimar el efecto de la lluvia y no se
   ofrecen escenarios de lluvia.
4. **La empresa no cambia el tráfico** (D-05). Si muchas empresas adoptaran los mismos horarios, el
   pico se movería y el pronóstico dejaría de valer.
5. **Costo social, no contable.** El costo valora el tiempo del trabajador (50 % del salario por hora)
   y el combustible en congestión. No es un gasto que aparezca en la contabilidad de la empresa.
6. **Datos de trabajadores sintéticos.** Zonas con centroides aproximados y salarios de una
   distribución lognormal; no representan a ninguna empresa real.
7. **Un solo modo de transporte**: vehículo particular, 1 persona por vehículo. No modela bus ni moto.
8. **Datos derivados de Google.** El repositorio solo publica estadísticos agregados con n ≥ 3, sin
   geometría ni respuestas de la API, con fines académicos. La geometría de los corredores sale de
   OpenStreetMap (atribución ODbL).
9. **El ahorro es una estimación con ruido.** Elegir el mínimo entre varias horas con pocas
   observaciones tiende a sobrestimar el ahorro; por eso se valida fuera de muestra (F2).
10. **Huecos en el perfil de entrenamiento.** Con el corte de F2 (4–23 nov) falta 46 % de las franjas
    con n ≥ 3: el martes no tiene ninguna y el miércoles casi ninguna (días sin recolección). El modelo
    (D-22) las rellena con la media de los otros días en la misma franja; para esos días el pronóstico
    es un perfil semanal, no uno propio. La semana de prueba no trae lunes: el backtesting mide mar–vie.
11. **El intervalo p25–p75 es angosto.** Con n = 3 por celda, el intervalo [p25, p75] del modelo
    cubre ~25 % de las observaciones de la semana de prueba (lo esperado sería 50 %; cálculo aproximado
    porque la prueba también está agregada). El rango de horas y costo que muestra el diagnóstico
    (p25–p75) **subestima** la incertidumbre real.
12. **El ahorro de mover horarios es pequeño y ruidoso.** Fuera de muestra (F2, empresa demo, 20
    plantillas sintéticas, rutas en línea recta) el optimizador con el umbral de F2 (Q5/mes) cumple
    ~71 % del ahorro que promete, y en 2 de 20 plantillas el ahorro realizado es negativo. Con 5
    plantillas la cifra variaba entre 39 % y 81 % según cuáles se tomaran. Con el objetivo en horas y
    el umbral de F3 (30 min/mes por persona, D-23) cumple ~83 % (2.2 h/mes por empresa de 100), pero
    alguna plantilla sigue empeorando (hasta −1.7 h/mes). Además, la semana de prueba es una sola y es la
    misma con la que se eligió el umbral, así que también es optimista.
    Hay que repetirlo cuando F1 tenga rutas de OSRM.
13. **Teletrabajo en los días que más le convienen a cada persona.** Con k días de teletrabajo, el
    cálculo deja en casa a cada quien los k días de la semana con más horas de tráfico en su ruta (F3).
    Si la empresa fija los días (p. ej. todos los viernes), el ahorro real es menor. Además, el tiempo
    de viaje que se evita (sin tráfico) se reporta aparte, en "horas de viaje evitadas": no es tráfico y
    no suma al titular. En las plantillas sintéticas, la línea base de teletrabajo es una regla fija
    (quien puede 2 días hoy ya teletrabaja 1), no un dato observado.
14. **El retraso de la Carretera a El Salvador (c2) se midió sobre otra ruta.** La ruta medida en el
    proyecto de tráfico mide 13.3 km porque se desvía por calles laterales a media carretera. La
    geometría del producto (OSRM) sigue la carretera y mide 10.7 km, 25 % menos. El retraso medido se
    aplica completo a quien recorre la carretera (`fraccion` se calcula sobre la geometría de OSRM), y
    no sabemos si el desvío tenía más o menos tráfico que la carretera. Importa porque c2 es ~45 % del
    costo de la sede demo (Trébol). Los otros cuatro corredores coinciden dentro de ±7 % en
    entrada; en salida, c1 y c5 miden 11–13 % más por los retornos de los extremos (`docs/cobertura.md`, T3).
15. **El agente redacta, no calcula, pero puede fallar.** El LLM elige qué herramientas llamar y
    cómo redactar; el validador comprueba cada cifra contra las salidas y, si alguna no tiene
    fuente tras un reintento, la respuesta sale con `verificada=false` (la interfaz debe
    marcarla). La exactitud depende del modelo elegido (D-21) y se midió con el set de
    `evaluacion/preguntas.json`; fuera de ese set no hay garantía. Sin llave de OpenRouter,
    `/chat` responde 503 (salvo las preguntas de ejemplo en caché).
16. **Las empresas creadas antes de F8 quedan sin dueño.** La migración `0003` deja las empresas que
    ya existían privadas y sin usuario: nadie las ve ni las puede borrar desde la API. Solo afecta a
    bases locales de antes del 9-dic; la empresa demo pública se crea sola al arrancar. Para
    recuperar una planilla vieja hay que volver a subirla desde una cuenta.
