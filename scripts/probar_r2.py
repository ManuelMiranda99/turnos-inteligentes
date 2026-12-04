"""Prueba las credenciales de Cloudflare R2 del .env sin mostrar ningún secreto.

    docker compose --profile herramientas run --rm herramientas python scripts/probar_r2.py

Comprueba: (1) listar el bucket, (2) escribir, leer y borrar un objeto de prueba,
(3) si DATOS_URL_PUBLICA está definida, leer ese objeto por la URL pública (solo lectura).
"""

from __future__ import annotations

import os
import sys
import time

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError

NECESARIAS = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"]


def ok(msg: str) -> None:
    print(f"  OK    {msg}")


def falla(msg: str) -> None:
    print(f"  FALLA {msg}")
    sys.exit(1)


def main() -> None:
    faltan = [v for v in NECESARIAS if not os.getenv(v)]
    if faltan:
        falla(f"faltan en .env: {', '.join(faltan)}")

    cuenta, bucket = os.environ["R2_ACCOUNT_ID"], os.environ["R2_BUCKET"]
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{cuenta}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    clave = f"prueba-conexion/{int(time.time())}.txt"
    contenido = b"turnos-inteligentes: prueba de conexion"
    print(f"Bucket: {bucket}  (cuenta {cuenta[:6]}...)")

    try:
        r = s3.list_objects_v2(Bucket=bucket, MaxKeys=5)
        ok(f"listar ({r.get('KeyCount', 0)} objetos en la primera página)")
        s3.put_object(Bucket=bucket, Key=clave, Body=contenido)
        ok("escribir")
        leido = s3.get_object(Bucket=bucket, Key=clave)["Body"].read()
        ok("leer") if leido == contenido else falla("leer: el contenido no coincide")
    except (ClientError, BotoCoreError) as e:
        falla(f"{type(e).__name__}: {e}")

    publica = os.getenv("DATOS_URL_PUBLICA", "").rstrip("/")
    try:
        if publica:
            r = httpx.get(f"{publica}/{clave}", timeout=20)
            if r.status_code == 200 and r.content == contenido:
                ok("leer por la URL pública (sin llaves)")
            else:
                print(f"  AVISO URL pública respondió {r.status_code}: ¿acceso público activado en el bucket?")
        else:
            print("  AVISO DATOS_URL_PUBLICA vacía: no se probó la lectura pública")
    finally:
        s3.delete_object(Bucket=bucket, Key=clave)
        ok("borrar el objeto de prueba")
    print("R2 listo para DVC.")


if __name__ == "__main__":
    main()
