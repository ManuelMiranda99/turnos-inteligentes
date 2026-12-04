# Servidor MCP (fase F4)

Vive **dentro de la API** (D-09): FastMCP montado en `http://localhost:8000/mcp` (transporte Streamable HTTP).
No es un servicio aparte del compose; esta carpeta solo documenta cómo conectarse.

Herramientas (definidas en `services/api/app/herramientas.py`): `listar_empresas`, `diagnostico`, `optimizar`,
`simular_escenario`, `escenarios_predefinidos`, `consultar_pronostico`. Ninguna escribe en la base.

Sin token solo se ven las empresas públicas (la demo). Con `Authorization: Bearer <token>` (de `/auth/token`),
también las del usuario.

Cómo probar (se completa en F4): MCP Inspector (`npx @modelcontextprotocol/inspector`) y Claude Desktop con `mcp-remote`.
Detalle en [docs/fases/F4-agente-mcp.md](../../docs/fases/F4-agente-mcp.md).
