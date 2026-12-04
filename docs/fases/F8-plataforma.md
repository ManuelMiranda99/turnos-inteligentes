# F8 · Plataforma para empresas (cuentas, registro y carga de datos)

| | |
|---|---|
| **Dueño** | C (dedicado: es la fase del integrante que no toca modelos) |
| **Fechas** | jueves 4 – domingo 7 |
| **Depende de** | F0. **No depende de los modelos**: puede empezar el primer día. |
| **Paralelo con** | F1, F2, F3, F4 |
| **Desbloquea** | F6 (la interfaz final se construye sobre las cuentas) |
| **Decisión que implementa** | D-19 |

Se numera F8 porque se agregó después del plan original, pero en el calendario va **en paralelo desde el día 1**.

## Objetivo

Una plataforma sencilla donde una empresa **se registra, crea su sede, carga su planilla y usa las
herramientas** (diagnóstico, optimizador, escenarios, agente) viendo solo sus datos. Convierte la demo
en un producto: el jurado ve el flujo de un cliente real, no solo una empresa de prueba.

## Alcance

**Sí:**
- Registro e inicio de sesión con correo y contraseña.
- Cada empresa pertenece a un usuario; un usuario solo ve y edita las suyas.
- Empresas **públicas** de demostración visibles sin cuenta (las usa el profesor y MCP sin token).
- Asistente de alta: sede → planilla (CSV con plantilla, por zona o datos de prueba) → diagnóstico.
- Validación del CSV con reporte por fila.
- Borrar mi empresa y todos sus datos.

**No (decirlo en limitaciones):** verificación de correo, recuperar contraseña, pagos, varios usuarios
por empresa, roles, inicio de sesión con Google, despliegue en producción.

## Antes de empezar

- `modelos.py` (`Empresa`, `Trabajador`), `routers/empresas.py`, `routers/analisis.py`, `services/ui/app.py`.
- `db.crear_tablas()` usa `create_all` sin migraciones (D-06): agregar columnas nuevas obliga a
  `docker compose down -v` en las máquinas de los demás. **Avisar en el grupo** cuando se haga el merge.

## Tareas

### 1. Usuarios y tokens en la API (día 4)

- Dependencias: `PyJWT`, `bcrypt`, `email-validator` (fijar versiones en `requirements.txt`).
- `modelos.Usuario`: `id`, `correo` (único, minúsculas), `hash_contrasena`, `nombre_organizacion`, `creado_en`.
- `modelos.Empresa`: agregar `usuario_id` (FK, nullable) y `publica: bool = False`.
- `app/seguridad.py`:
  - `hashear(contrasena)` / `verificar(contrasena, hash)` con bcrypt.
  - `crear_token(usuario_id)`: JWT HS256, expira en 8 h, firmado con `JWT_SECRET` del `.env`.
  - `usuario_opcional` y `usuario_requerido`: dependencias de FastAPI con `OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)`.
- `.env.example`: `JWT_SECRET=` con instrucción para generarlo (`openssl rand -hex 32`).
  Si falta, la API no arranca y lo dice (no usar un valor por defecto inseguro).
- `routers/auth.py`:

| Método | Ruta | Hace |
|---|---|---|
| POST | `/auth/registro` | correo, contraseña (mín. 10 caracteres), nombre de la organización → crea usuario y devuelve token |
| POST | `/auth/token` | formulario OAuth2 (`username`=correo, `password`) → token. Habilita el botón **Authorize** de `/docs` |
| GET | `/auth/yo` | datos del usuario actual |
| DELETE | `/auth/yo` | borra la cuenta y sus empresas (cascada) |

Mensaje de error de inicio de sesión genérico ("correo o contraseña incorrectos"), sin decir cuál falló.

### 2. Aislamiento entre empresas (día 5)

Una sola función decide el acceso, en `servicio.py`:

```python
def empresa_visible(db, empresa_id, usuario, escribir=False) -> Empresa:
    # pública: cualquiera puede leer; nadie puede escribir (protege la demo)
    # privada: solo su dueño lee y escribe
    # si no tiene acceso → 404 (no 403: no revelar que existe)
```

Aplicarla en **todos** los endpoints con `empresa_id`:

| Endpoint | Sin cuenta | Dueño | Otro usuario |
|---|---|---|---|
| `GET /empresas` | solo públicas | públicas + suyas | públicas + suyas |
| `POST /empresas` | 401 | crea con `usuario_id` | — |
| `GET /empresas/{id}`, diagnóstico, optimizar, escenarios | pública sí | sí | 404 |
| Crear trabajadores, CSV, datos de prueba, borrar | 401 / 403 en pública | sí | 404 |

`/optimizar` y `/escenarios` no guardan nada, por eso se permiten sobre la empresa pública.
Coordinar con A (F4): las herramientas MCP llaman a esta misma función.

### 3. Carga de la planilla pensada para RRHH (día 5–6)

Una empresa conoce la zona de cada trabajador, no sus coordenadas. Mejorar `POST /empresas/{id}/trabajadores/csv`:
- `GET /plantilla.csv`: plantilla con encabezados y 3 filas de ejemplo
  (`codigo, zona, lat, lon, salario_mensual, hora_entrada, ventana_inicio, ventana_fin, puede_teletrabajar, dias_teletrabajo_max, dias_teletrabajo_actuales, area`).
- `lat`/`lon` **opcionales**: si faltan, asignar un punto aleatorio (con semilla) dentro del radio de la
  zona de `config/zonas.yaml` y marcar `ubicacion_aproximada=True`. El diagnóstico lo advierte.
- Zona validada contra `zonas.yaml` (sin distinguir mayúsculas ni tildes: "zona 7" = "Zona 7").
- Respuesta del CSV: `{importados, errores: [{fila, campo, mensaje}]}`. Si hay errores, no importa nada
  (todo o nada) y la UI muestra la tabla de errores.
- **Privacidad:** no pedir nombres (solo `codigo`); redondear coordenadas a 3 decimales (~100 m) al
  guardar; aviso en la UI: "No subas nombres ni direcciones exactas". Agregar a limitaciones.md.

### 4. Interfaz: cuentas y asistente de alta (día 6–7)

En `services/ui/` (Streamlit, D-07):
- `app.py` se divide en páginas (`pages/`): **Entrar**, **Registrarse**, **Mis empresas**, **Nueva empresa**, y las de análisis (F6).
- El token vive en `st.session_state`; un cliente `httpx` con el encabezado `Authorization` en cada llamada.
  Botón "Salir" que borra el estado.
- Sin sesión: se ve la empresa de demostración en modo lectura y un botón "Crea tu cuenta".
- **Nueva empresa** (asistente de 3 pasos con `st.session_state` como paso actual):
  1. Sede: nombre + ubicación. Clic en el mapa con `streamlit-folium`, o elegir una sede de prueba.
     **Sin geocodificar direcciones con Google** (D-02).
  2. Planilla: descargar plantilla → subir CSV → tabla de errores o vista previa en mapa. O "usar datos de prueba (n, semilla)".
  3. Listo: botón "Ver diagnóstico" que lleva a la página de análisis.
- **Mis empresas:** lista con número de trabajadores, fecha de creación y botón borrar (con confirmación).

### 5. Empresa pública de demostración (día 7, coordinar con F6)

- Al arrancar la API, si no existe, crear la empresa demo (`publica=True`, sin dueño) con la sede elegida
  en F1 y semilla fija. Así el profesor, MCP y la UI sin sesión tienen algo que mostrar.
- Variable `CREAR_DEMO=1` por defecto en el compose.

### 6. Opcional: acceso público durante la presentación (F7)

Si se quiere que el jurado abra la plataforma desde su celular: `cloudflared tunnel --url http://localhost:8501`
desde la laptop de la demo da una URL temporal `trycloudflare.com` sin configurar cuenta.
Solo durante la presentación; apagarlo al terminar. No es requisito del enunciado.

## Pruebas (`tests/test_auth.py`)

- Registro, token y `/auth/yo`.
- Correo duplicado → 409. Contraseña corta → 422. Inicio de sesión incorrecto → 401 con mensaje genérico.
- Usuario B no ve ni modifica la empresa de A (404 en cada endpoint).
- La empresa pública se lee sin token y no se puede modificar (403).
- CSV sin lat/lon asigna punto dentro de la zona; CSV con una fila mala no importa nada y reporta la fila.
- Borrar la cuenta borra empresas y trabajadores.
- Actualizar `test_api.py`: el flujo actual ahora se registra primero.

## Terminado cuando

- [ ] Registro, inicio de sesión y `/docs` con **Authorize** funcionando.
- [ ] Aislamiento probado en todos los endpoints.
- [ ] CSV con plantilla, zona sin coordenadas y reporte de errores.
- [ ] UI con páginas de cuenta y asistente de alta.
- [ ] Empresa demo pública creada al arrancar.
- [ ] D-19 escrita; limitaciones de la plataforma en limitaciones.md.

## Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| El aislamiento rompe las pruebas y la demo a última hora | Mergear el 6 como tarde; desde el 7 solo correcciones |
| `streamlit-folium` da problemas | Campos de latitud y longitud + vista previa con `st.map` |
| No da tiempo | Recortar en este orden: túnel → asistente (dejar formulario simple) → zona sin coordenadas. **No se recorta:** registro, inicio de sesión y aislamiento |

## Preguntas de la defensa sobre esta fase

- ¿Cómo protegen los datos de los trabajadores? → Sin nombres, coordenadas redondeadas, cada empresa aislada, contraseñas con bcrypt, borrar cuenta borra todo.
- ¿Por qué no Google para ubicar la sede? → D-02; clic en el mapa de OSM.
- ¿Esto escala a muchas empresas? → El cálculo es por empresa; el límite es OSRM y el optimizador (medido en F3/F5).
