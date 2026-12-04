# Copia versionada del perfil agregado (D-15)

`perfil_retraso.parquet`: retraso medio y percentiles por corredor-sentido × día × franja de 10 min, con n ≥ 3.
Solo estadísticos agregados (nunca respuestas ni geometría de Google). Garantiza que `docker compose up`
funcione en cualquier máquina sin DVC ni credenciales. Si existe `data/agregados/...`, la API usa ese.
Se actualiza con `scripts/exportar_agregados.py` y copiando el resultado aquí.

`pronostico_modelo.parquet`: el modelo campeón de F2 (D-22), mismas columnas, sin huecos lun–vie 05:00–20:50
(`n` = observaciones de entrenamiento detrás de cada franja, siempre ≥ 3). La API lo prefiere sobre el perfil.
Se regenera con `scripts/modelos_perfil.py` (ver docs/modelos.md).
