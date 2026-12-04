# Copia versionada del perfil agregado (D-15)

`perfil_retraso.parquet`: retraso medio y percentiles por corredor-sentido × día × franja de 10 min, con n ≥ 3.
Solo estadísticos agregados (nunca respuestas ni geometría de Google). Garantiza que `docker compose up`
funcione en cualquier máquina sin DVC ni credenciales. Si existe `data/agregados/...`, la API usa ese.
Se actualiza con `scripts/exportar_agregados.py` y copiando el resultado aquí.
