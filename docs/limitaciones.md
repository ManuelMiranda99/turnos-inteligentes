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

## 10. Plataforma mínima

La plataforma (F8) es un prototipo: sin verificación de correo, sin recuperar contraseña, un usuario por
empresa, sin roles ni pagos, y corre en local (no está desplegada en producción). Las empresas no deben
subir nombres ni direcciones exactas: se pide un código por trabajador y las coordenadas se redondean a
~100 m. Si la planilla trae solo la zona, la ubicación se aproxima dentro de la zona y el diagnóstico lo advierte.
