# Airflow en modo standalone (un contenedor, SQLite, sin Celery) para el DAG `reentreno_diario` (F5).
FROM apache/airflow:2.10.5-python3.12

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/* \
 && git config --system --add safe.directory /opt/airflow/repo

# Las dependencias del pipeline van en su propio entorno: dvc y mlflow piden versiones que chocan con
# las restricciones de Airflow. El DAG las usa con /opt/pipeline/bin/python.
COPY services/herramientas/requirements.txt /tmp/pipeline/herramientas/requirements.txt
COPY services/airflow/requirements.txt /tmp/pipeline/airflow/requirements.txt
RUN python -m venv /opt/pipeline \
 && /opt/pipeline/bin/pip install --no-cache-dir -r /tmp/pipeline/airflow/requirements.txt \
 && mkdir -p /opt/airflow/corridas /opt/airflow/estado \
 && chown -R airflow:root /opt/airflow/corridas /opt/airflow/estado \
 && chmod -R g+rwX /opt/airflow/corridas /opt/airflow/estado

COPY --chmod=755 services/airflow/arrancar.sh /arrancar.sh
# Respaldo de .gitattributes: un clon de Windows con CRLF rompería el entrypoint ('bash\r')
RUN sed -i 's/\r$//' /arrancar.sh
USER airflow
ENTRYPOINT ["/usr/bin/dumb-init", "--", "/arrancar.sh"]
