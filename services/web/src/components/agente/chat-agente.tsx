"use client";

import { SendHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Aviso } from "@/components/aviso";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { RespuestaAgente, SalidaChat, TurnoChat } from "@/lib/agente/tipos";
import { cn } from "@/lib/utils";

type Mensaje =
  | { rol: "usuario"; texto: string }
  | { rol: "asistente"; respuesta: RespuestaAgente; nota?: string }
  | { rol: "error"; texto: string };

const numero = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 2 });

function Respuesta({ r, nota }: { r: RespuestaAgente; nota?: string }) {
  return (
    <div className="space-y-3">
      {!r.verificada && (
        <Aviso tipo="error">
          <strong>Cifras sin verificar.</strong> Alguna cifra de esta respuesta no coincide con lo que devolvieron las
          herramientas. No la uses para decidir sin revisarla en el diagnóstico o en antes/después.
        </Aviso>
      )}
      {r.restricciones_interpretadas && (
        <p className="rounded-md border-l-4 border-primary/40 bg-muted/40 px-3 py-1.5 text-sm">
          {r.restricciones_interpretadas}
        </p>
      )}
      <p className="whitespace-pre-line text-sm leading-relaxed">{r.respuesta}</p>
      {r.cifras.length > 0 && (
        <details className="rounded-md border text-sm" open>
          <summary className="cursor-pointer px-3 py-1.5 text-xs font-medium text-muted-foreground">
            De dónde sale cada cifra ({r.cifras.length})
          </summary>
          <table className="w-full text-xs">
            <thead className="bg-muted/50 text-left text-muted-foreground">
              <tr>
                <th className="px-3 py-1.5 text-right font-medium">Cifra</th>
                <th className="px-3 py-1.5 font-medium">Herramienta</th>
                <th className="px-3 py-1.5 font-medium">Campo</th>
              </tr>
            </thead>
            <tbody>
              {r.cifras.map((c, i) => (
                <tr key={i} className="border-t">
                  <td className="px-3 py-1 text-right tabular-nums">{numero.format(c.valor)}</td>
                  <td className="px-3 py-1 font-mono">{c.herramienta}</td>
                  <td className="px-3 py-1 font-mono text-muted-foreground">{c.campo}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
      <p className="text-xs text-muted-foreground">
        {r.verificada ? "Cifras verificadas contra las herramientas" : "Sin verificar"} · {r.modelo}
        {r.latencia_ms > 0 && ` · ${numero.format(r.latencia_ms / 1000)} s`}
      </p>
      {nota && <Aviso>{nota}</Aviso>}
    </div>
  );
}

export function ChatAgente({ empresaId, ejemplos, esDemo }: { empresaId: number; ejemplos: string[]; esDemo: boolean }) {
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [texto, setTexto] = useState("");
  const [pendiente, setPendiente] = useState(false);
  const final = useRef<HTMLDivElement>(null);

  // Con llaves: en navegadores nuevos scrollIntoView devuelve una promesa, y React la tomaría como limpieza
  useEffect(() => {
    final.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [mensajes, pendiente]);

  async function enviar(pregunta: string) {
    const mensaje = pregunta.trim();
    if (!mensaje || pendiente) return;
    // Historial para el agente: solo los turnos con texto (sin errores), los últimos 10
    const historial: TurnoChat[] = mensajes.flatMap((m): TurnoChat[] =>
      m.rol === "usuario" ? [{ rol: "usuario", contenido: m.texto }]
        : m.rol === "asistente" ? [{ rol: "asistente", contenido: m.respuesta.respuesta }] : []).slice(-10);
    setMensajes((ms) => [...ms, { rol: "usuario", texto: mensaje }]);
    setTexto("");
    setPendiente(true);
    try {
      const res = await fetch(`/empresas/${empresaId}/agente/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje, historial }),
      });
      const salida = (await res.json().catch(() => ({ error: "Respuesta inesperada del servidor." }))) as SalidaChat;
      setMensajes((ms) => [...ms, "respuesta" in salida
        ? { rol: "asistente", respuesta: salida.respuesta, nota: salida.nota }
        : { rol: "error", texto: salida.error }]);
    } catch {
      setMensajes((ms) => [...ms, { rol: "error", texto: "No pudimos enviar la pregunta. Revisa tu conexión e intenta de nuevo." }]);
    } finally {
      setPendiente(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Pregúntale al asesor de horarios</CardTitle>
        <CardDescription>
          Escribe tu política en tus palabras. El agente la convierte en restricciones, usa las mismas herramientas que
          el diagnóstico y el antes/después, y muestra de dónde sale cada cifra.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2" aria-label="Preguntas de ejemplo">
          {ejemplos.map((p) => (
            <Button key={p} type="button" variant="outline" size="sm" className="h-auto whitespace-normal py-1.5 text-left"
              disabled={pendiente} onClick={() => enviar(p)}>
              {p}
            </Button>
          ))}
        </div>
        {!esDemo && (
          <p className="text-xs text-muted-foreground">
            Las respuestas de ejemplo guardadas solo existen para la empresa demo; aquí responde el agente en vivo.
          </p>
        )}

        <div className="space-y-4" aria-live="polite">
          {mensajes.map((m, i) => (
            <div key={i} className={cn("flex", m.rol === "usuario" ? "justify-end" : "justify-start")}>
              <div className={cn("max-w-[85%] rounded-xl px-4 py-3",
                m.rol === "usuario" ? "bg-primary text-sm text-primary-foreground" : "w-full border bg-card")}>
                {m.rol === "usuario" ? m.texto
                  : m.rol === "asistente" ? <Respuesta r={m.respuesta} nota={m.nota} />
                    : <Aviso tipo="error" className="border-0 bg-transparent p-0">{m.texto}</Aviso>}
              </div>
            </div>
          ))}
          {pendiente && (
            <p className="text-sm text-muted-foreground" role="status">
              El agente está consultando las herramientas; puede tardar hasta un minuto.
            </p>
          )}
          <div ref={final} />
        </div>

        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void enviar(texto); }}>
          <label htmlFor="pregunta" className="sr-only">Tu pregunta</label>
          <textarea
            id="pregunta"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              // Del propio textarea, no del estado: el estado puede venir de un render anterior
              if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void enviar(e.currentTarget.value); }
            }}
            rows={2}
            maxLength={1000}
            placeholder="Ej.: Ventas debe estar completo a las 9:00 y Mixco puede teletrabajar 2 días. ¿Cuánto ahorramos?"
            className="min-h-[44px] flex-1 resize-y rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
          <Button type="submit" disabled={pendiente || !texto.trim()} aria-label="Enviar">
            <SendHorizontal className="size-4" />
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
