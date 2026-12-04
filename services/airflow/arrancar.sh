#!/usr/bin/env bash
# Crea el usuario admin con la contraseña del .env (AIRFLOW_ADMIN_PASSWORD) y arranca en modo standalone.
set -euo pipefail
airflow db migrate
if ! airflow users list -o plain | awk '{print $2}' | grep -qx admin; then
  airflow users create --username admin --password "${AIRFLOW_ADMIN_PASSWORD:?definir AIRFLOW_ADMIN_PASSWORD en .env}" \
    --firstname Admin --lastname Turnos --role Admin --email admin@example.com
fi
exec airflow standalone
