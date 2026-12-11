# Servidor MCP (F4)

Vive **dentro de la API** (D-09): FastMCP montado en `http://localhost:8000/mcp` (transporte
*Streamable HTTP*), con el mismo `docker compose up --build`; no es un servicio aparte.
Las herramientas están definidas una vez en `services/api/app/herramientas.py` y **ninguna
escribe en la base**. El agente de `/chat` usa esas mismas funciones (Plan B de F4, D-27).

| Herramienta | Entrada | Salida |
|---|---|---|
| `listar_empresas` | — | id, nombre, n.º de trabajadores |
| `diagnostico` | `empresa_id` | resumen D-12 + 10 trabajadores con más horas + cobertura % |
| `optimizar` | `empresa_id`, restricciones (áreas, mínimos, cambio máximo, teletrabajo) | `Comparacion` con equidad |
| `simular_escenario` | `empresa_id`, cambios por zona/área | `Comparacion` |
| `escenarios_predefinidos` | — | escenarios de la demo (nombre y descripción) |
| `aplicar_escenario_predefinido` | `empresa_id`, `nombre` | `Comparacion` |
| `consultar_pronostico` | corredor, sentido, día (0=lunes), hora | retraso medio, p25 y p75 en minutos |

Acceso (D-19): sin token solo se ve la empresa demo pública; con `Authorization: Bearer <token>`
(el `access_token` de `/auth/token` o `/auth/registro`) también las de ese usuario. Una empresa
ajena responde "No existe", y un token inválido o vencido da error, como en el REST.

## Probar con MCP Inspector

```bash
docker compose up --build          # API en http://localhost:8000
npx @modelcontextprotocol/inspector
```

En el Inspector: *Transport type* = **Streamable HTTP**, *URL* =
`http://localhost:8000/mcp`, *Connect*. Después *List Tools* y llama `diagnostico` con el
`empresa_id` que devuelva `listar_empresas`. Si la API exige Sesión, el header lo pone el
propio Inspector.

## Claude Desktop (con `mcp-remote` como puente)

Claude Desktop habla stdio; `mcp-remote` puentea a nuestro HTTP. En
`claude_desktop_config.json` (Claude → Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "turnos-inteligentes": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://localhost:8000/mcp"]
    }
  }
}
```

Para ver tus empresas privadas, agrega el encabezado con tu token:

```json
"args": ["-y", "mcp-remote", "http://localhost:8000/mcp",
         "--header", "Authorization:${AUTH_HEADER}"],
"env": { "AUTH_HEADER": "Bearer <tu-token>" }
```

Si instalaste Node con nvm, Claude Desktop puede no encontrar `npx`: pon su ruta completa en
`command` (la que da `which npx`, o `where npx` en Windows).

Reinicia Claude Desktop y pide, p. ej.: «¿Cuánto le cuesta el tráfico a la empresa demo?
Usa las herramientas de turnos-inteligentes.».

## Verificación rápida sin clientes

```bash
curl -sL http://localhost:8000/mcp -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"0"}}}'
```

Debe responder el `result` con `serverInfo.name = "Turnos Inteligentes"`. La prueba
automatizada del endpoint montado está en `services/api/tests/test_f4_agente_mcp.py`
(`test_mcp_montado_en_http`), y verifica initialize → `tools/list` → `tools/call`.
