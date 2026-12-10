import { z } from "zod";

import { api, API_URL, mensajeError } from "@/lib/api";
import { respuestaGuardada } from "@/lib/agente/ejemplos";
import type { RespuestaAgente, SalidaChat } from "@/lib/agente/tipos";
import { leerToken } from "@/lib/sesion";

const Entrada = z.object({
  mensaje: z.string().trim().min(1, "Escribe una pregunta").max(1000, "Máximo 1,000 caracteres"),
  historial: z.array(z.object({ rol: z.enum(["usuario", "asistente"]), contenido: z.string().max(4000) })).max(20).default([]),
});

const json = (cuerpo: SalidaChat, status = 200) => Response.json(cuerpo, { status });

/** Mensaje cuando el agente en vivo no responde, según lo que dijo la API. */
function motivo(status: number, detalle: unknown): string {
  if (status === 501) return "El agente en vivo todavía no está disponible en esta versión (llega con la fase F4).";
  if (status === 0) return "No pudimos conectar con el servidor del agente.";
  return mensajeError(detalle, "El agente no pudo responder en este momento.");
}

/**
 * El navegador nunca habla con la API (D-07): este handler reenvía la pregunta a `/chat` con el token de la
 * cookie. Si el agente no está disponible (F4 sin integrar, sin llave de OpenRouter o la API caída), responde
 * con la respuesta guardada de F4 cuando la pregunta es de ejemplo y la empresa es la demo (plan B de F6).
 */
export async function POST(request: Request, ctx: RouteContext<"/empresas/[id]/agente/chat">) {
  const id = Number((await ctx.params).id);
  if (!Number.isInteger(id)) return json({ error: "Empresa no encontrada." }, 404);
  const r = Entrada.safeParse(await request.json().catch(() => null));
  if (!r.success) return json({ error: r.error.issues.map((i) => i.message).join(". ") }, 400);

  // Sin acceso, la API responde 404 igual que si no existiera (D-19)
  const { data: empresa } = await (await api()).GET("/empresas/{empresa_id}", { params: { path: { empresa_id: id } } });
  if (!empresa) return json({ error: "Empresa no encontrada." }, 404);

  const token = await leerToken();
  let status = 0;
  let detalle: unknown;
  try {
    const res = await fetch(`${API_URL}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify({ empresa_id: id, mensaje: r.data.mensaje, historial: r.data.historial }),
      cache: "no-store",
      signal: AbortSignal.timeout(120_000),
    });
    status = res.status;
    detalle = await res.json().catch(() => null);
    if (res.ok) return json({ respuesta: detalle as RespuestaAgente });
  } catch {
    status = 0; // API caída o tiempo agotado
  }

  if (status === 0 || status === 501 || status === 502 || status === 503) {
    const guardada = respuestaGuardada(r.data.mensaje, empresa);
    if (guardada) return json({ respuesta: guardada, nota: `${motivo(status, detalle)} Esta es la respuesta guardada de la pregunta de ejemplo.` });
    const sugerencia = empresa.publica ? " Prueba con una de las preguntas de ejemplo." : "";
    return json({ error: motivo(status, detalle) + sugerencia }, 503);
  }
  return json({ error: motivo(status, detalle) }, status >= 500 ? 502 : status);
}
