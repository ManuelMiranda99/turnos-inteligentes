/**
 * Respuesta de `/chat` según F4 (`ChatOut` en services/api/app/esquemas.py de la rama f4-agente-mcp).
 * F4 todavía no está en main, así que estos tipos no salen de api-tipos.ts: cuando entre, regenerar con
 * `npm run api:tipos` y reemplazarlos por components["schemas"]["ChatOut"].
 */
export type Cifra = { valor: number; herramienta: string; campo: string };

export type RespuestaAgente = {
  respuesta: string;
  restricciones_interpretadas: string;
  cifras: Cifra[];
  verificada: boolean;
  modelo: string;
  latencia_ms: number;
  costo_usd?: number | null;
  herramientas_usadas?: string[];
  /** Solo en la web: la respuesta vino de las guardadas de F4 (plan B), no del agente en vivo. */
  guardada?: boolean;
};

export type TurnoChat = { rol: "usuario" | "asistente"; contenido: string };

/** Lo que devuelve el Route Handler de la web (/empresas/[id]/agente/chat). */
export type SalidaChat = { respuesta: RespuestaAgente; nota?: string } | { error: string };
