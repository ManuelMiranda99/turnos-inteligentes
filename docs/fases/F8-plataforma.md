# F8 · Plataforma para empresas (Next.js)

| | |
|---|---|
| **Dueño** | C (línea de producto: F8 → F6) |
| **Fechas** | jueves 4 – domingo 7 |
| **Depende de** | F0. **No depende de los modelos**: empieza el primer día. |
| **Paralelo con** | F1, F2, F3, F4 |
| **Desbloquea** | F6 (pantallas de análisis sobre esta base) |
| **Decisiones que implementa** | D-07 (revisada: Next.js), D-19 |

Se numera F8 porque se agregó después del plan original, pero va **en paralelo desde el día 1**.

## Objetivo

Mostrar el producto de forma visual: una empresa **se registra, crea su sede, carga su planilla y usa
las herramientas** (diagnóstico, optimizador, escenarios, agente) viendo solo sus datos. Esta fase
construye la base de la aplicación web en Next.js, las cuentas y el alta. F6 agrega las pantallas de análisis.

Reemplaza a la interfaz de Streamlit (`services/ui`). Streamlit se queda en el compose hasta que la
web tenga las mismas funciones (final de F6) y entonces se borra.

## Tecnología

| Pieza | Elección | Por qué |
|---|---|---|
| Framework | **Next.js 16** (App Router) + **React 19** + TypeScript | Decisión del equipo; SSR y rutas de servidor para no exponer el token |
| Estilos | **Tailwind CSS 4** + componentes **shadcn/ui** | Se copian al repo, sin dependencia pesada; formularios, tablas y diálogos listos |
| Mapas | **react-leaflet 5** + **Leaflet 1.9** con teselas de OpenStreetMap | Sin Google (D-02); clic en el mapa para ubicar la sede |
| Gráficas | **Recharts 3** | Barras y antes/después en pocas líneas |
| Cliente de la API | **openapi-typescript** + **openapi-fetch** | Tipos generados del `openapi.json` de FastAPI: si F3 cambia el contrato, el build falla |
| Validación de formularios | **zod 4** | Mismos límites que Pydantic (correo, contraseña, horas HH:MM) |
| Runtime | Node 24 LTS, `output: "standalone"` | Imagen de Docker pequeña |

Versiones vigentes al 4-dic (`npm view`): next 16.5.0, react 19.3.1, tailwindcss 4.3.5,
react-leaflet 5.0.0, leaflet 1.9.4, recharts 3.11.3, openapi-typescript 7.13.0, openapi-fetch 0.17.0,
zod 4.6.7. Fijarlas en `package.json` (sin `^`) y usar `package-lock.json`.

### Arquitectura: el navegador nunca habla con FastAPI

```
Navegador ──► web (Next.js, puerto 3000) ──► api (FastAPI, http://api:8000 dentro del compose)
              │  páginas con Server Components
              │  Server Actions / Route Handlers
              └─ cookie httpOnly "sesion" con el JWT de FastAPI
```

- Todas las llamadas a la API salen del **servidor de Next** (Server Components, Server Actions o
  Route Handlers en `app/api/...`), con `API_URL=http://api:8000` y el token leído de la cookie.
- El JWT vive en una cookie `httpOnly`, `sameSite=lax`, expira en 8 h. El JavaScript del navegador no lo ve.
- Sin CORS: el navegador solo habla con Next.
- La protección de rutas privadas va en el archivo de intercepción de peticiones de Next
  (`proxy.ts` en Next 16; en versiones anteriores se llamaba `middleware.ts`; verificar en la
  documentación de la versión instalada): sin cookie, redirige a `/entrar`.

## Tareas

### 1. Cuentas en la API (FastAPI, día 4)

- Dependencias en `services/api/requirements.txt` (fijar versiones): `PyJWT`, `bcrypt`, `email-validator`.
- `modelos.Usuario`: `id`, `correo` (único, minúsculas), `hash_contrasena`, `nombre_organizacion`, `creado_en`.
- `modelos.Empresa`: agregar `usuario_id` (FK, nullable) y `publica: bool = False`.
- `app/seguridad.py`: `hashear` / `verificar` (bcrypt); `crear_token(usuario_id)` (JWT HS256, 8 h,
  `JWT_SECRET` del `.env`; si falta, la API no arranca y lo dice); dependencias `usuario_opcional` y
  `usuario_requerido` con `OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)`.
- `routers/auth.py`:

| Método | Ruta | Hace |
|---|---|---|
| POST | `/auth/registro` | correo, contraseña (mín. 10), nombre de la organización → usuario + token |
| POST | `/auth/token` | formulario OAuth2 → token. Activa el botón **Authorize** de `/docs` |
| GET | `/auth/yo` | usuario actual |
| DELETE | `/auth/yo` | borra la cuenta y sus empresas |

- `docker-compose.yml`: pasar `JWT_SECRET` a la API.
- Al cambiar el modelo de datos, crear la migración (D-25, ver README "Cambiar el modelo de datos"):
  `cd services/api` → `uv run python ../../scripts/nueva_migracion.py "usuarios y empresas publicas"`.
  `usuario_id` es nullable, y `publica` lleva el default **en `modelos.py`** (la migración se genera de ahí):
  `publica: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa.false())`, para las
  empresas que ya existen. Los demás no borran nada: la API migra sola al arrancar.

### 2. Aislamiento entre empresas (FastAPI, día 5)

Una sola función decide el acceso, en `servicio.py`, y la usan **todos** los endpoints con `empresa_id`
y las herramientas MCP (coordinar con A, F4):

```python
def empresa_visible(db, empresa_id, usuario, escribir=False) -> Empresa:
    # pública: cualquiera lee; nadie escribe (protege la demo)
    # privada: solo su dueño
    # sin acceso → 404 (no revela que existe)
```

| Endpoint | Sin cuenta | Dueño | Otro usuario |
|---|---|---|---|
| `GET /empresas` | solo públicas | públicas + suyas | públicas + suyas |
| `POST /empresas` | 401 | crea con `usuario_id` | — |
| Leer, diagnóstico, optimizar, escenarios | pública sí | sí | 404 |
| Trabajadores, CSV, datos de prueba, borrar | 401 / 403 en pública | sí | 404 |

Empresa demo pública: al arrancar la API, si no existe, crearla (`publica=True`, sin dueño) con la sede
que elija F1 y semilla fija. La usan el profesor, MCP sin token y la web sin sesión.

### 3. Carga de planilla pensada para RRHH (FastAPI, día 5)

- `GET /plantilla.csv` con encabezados y 3 filas de ejemplo.
- `lat`/`lon` opcionales: si faltan, punto dentro del radio de la zona (`config/zonas.yaml`, con semilla)
  y `ubicacion_aproximada=True`.
- Zona validada contra `zonas.yaml` sin distinguir mayúsculas ni tildes.
- Respuesta `{importados, errores: [{fila, campo, mensaje}]}`; si hay errores no importa nada.
- Solo `codigo` por trabajador (sin nombres); coordenadas redondeadas a 3 decimales al guardar.

### 4. Proyecto Next.js (día 4–5)

```bash
npx create-next-app@16.5.0 services/web --typescript --tailwind --eslint --app --src-dir --no-import-alias
```
```bash
cd services/web && npx shadcn@latest init
```

- `next.config.ts`: `output: "standalone"`.
- `src/lib/api.ts`: cliente `openapi-fetch` con `baseUrl = process.env.API_URL` y el token de la cookie
  (solo importable desde código de servidor: `import "server-only"`).
- `npm run api:tipos` → `openapi-typescript http://localhost:8000/openapi.json -o src/lib/api-tipos.ts`
  (con la API levantada). Hacer commit del archivo generado.
- `services/web/Dockerfile` multi-etapa (`node:24-alpine`): `npm ci` → `npm run build` → copiar
  `.next/standalone`, `.next/static` y `public`; `ENV HOSTNAME=0.0.0.0 PORT=3000`; `CMD ["node", "server.js"]`.
- En `docker-compose.yml`, servicio `web`: puerto `3000:3000`, `API_URL=http://api:8000`,
  `depends_on: api: condition: service_healthy`.
- Todo con `npm`: funciona igual en Windows, Mac y Linux.

### 5. Páginas de cuenta y alta (día 5–7)

| Ruta | Contenido |
|---|---|
| `/` | Presentación del producto, botones "Ver la demo" y "Crear cuenta" |
| `/registro`, `/entrar` | Formularios (zod + Server Action); al éxito, cookie y redirección a `/empresas` |
| `/salir` | Borra la cookie |
| `/empresas` | Mis empresas: nombre, n.º de trabajadores, fecha; borrar con confirmación |
| `/empresas/nueva` | Asistente de 3 pasos (abajo) |
| `/demo` | Redirige a la empresa pública en modo lectura |
| `/empresas/[id]` | Página de la empresa; F6 agrega diagnóstico, optimizar y agente como pestañas |

Asistente `/empresas/nueva`:
1. **Sede:** nombre + clic en el mapa (react-leaflet, carga solo en el cliente con `dynamic(..., { ssr: false })`)
   o elegir una sede de prueba (`GET /empresas/sedes-de-prueba`). Atribución "© OpenStreetMap contributors".
2. **Planilla:** descargar plantilla → subir CSV (el Server Action reenvía el archivo a FastAPI) → tabla de
   errores por fila o vista previa en el mapa. O "usar datos de prueba" (n, semilla).
3. **Listo:** botón a `/empresas/[id]`.

### 6. Calidad (día 7)

- `npm run lint` y `npm run build` sin errores (el build valida los tipos contra la API).
- Prueba manual del flujo completo en el compose: registro → alta → CSV → ver empresa → salir → entrar.
- Pruebas de la API en `services/api/tests/test_auth.py`:
  registro, token, `/auth/yo`; correo duplicado → 409; contraseña corta → 422; inicio de sesión incorrecto
  → 401 genérico; usuario B no ve la empresa de A (404); pública legible sin token y no modificable (403);
  CSV sin lat/lon; CSV con fila mala no importa nada; borrar cuenta borra todo.
  Actualizar `test_api.py` para que se registre primero.

## Progreso

Lo actualiza quien trabaja la fase (o la skill `fase`) al terminar cada tarea.
Una tarea a medias se marca `[ ]` con una nota `(en curso: …)`.

- [x] 1. Cuentas en la API (FastAPI, día 4)
- [x] 2. Aislamiento entre empresas (FastAPI, día 5)
- [x] 3. Carga de planilla pensada para RRHH (FastAPI, día 5)
- [x] 4. Proyecto Next.js (día 4–5)
- [ ] 5. Páginas de cuenta y alta (día 5–7)
- [ ] 6. Calidad (día 7)

## Terminado cuando

- [x] Cuentas, aislamiento y CSV por zona en la API, con pruebas.
- [ ] Servicio `web` en el compose (http://localhost:3000) con registro, inicio de sesión, mis empresas y asistente de alta.
- [x] Tipos generados desde el `openapi.json`; `npm run build` sin errores.
- [ ] Empresa demo pública visible sin sesión.
- [ ] D-07 y D-19 actualizadas.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| El aislamiento rompe pruebas a última hora | Merge a más tardar el 6; desde el 7 solo correcciones |
| Leaflet da problemas con SSR | Import dinámico sin SSR; si sigue, campos de latitud/longitud y mapa solo de vista |
| No da tiempo | Recortar: asistente → formulario de una página; CSV por zona → CSV con coordenadas. **No se recorta:** registro, inicio de sesión y aislamiento |
