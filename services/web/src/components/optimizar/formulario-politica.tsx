"use client";

import { startTransition, useActionState, useState } from "react";

import { compararPolitica, type EstadoPolitica } from "@/app/empresas/[id]/optimizar/acciones";
import { Aviso } from "@/components/aviso";
import { ResultadoPolitica, type TrabajadorBase } from "@/components/optimizar/resultado-politica";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { components } from "@/lib/api-tipos";
import { cn } from "@/lib/utils";

type Escenario = components["schemas"]["EscenarioPredefinido"];

const selector =
  "h-9 w-full rounded-md border border-input bg-transparent px-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function Errores({ estado, campo }: { estado: EstadoPolitica; campo: string }) {
  const e = estado.campos?.[campo];
  return e ? <p className="text-sm text-destructive">{[...new Set(e)].join(". ")}</p> : null;
}

/** Medido con el compose y OSRM (10-dic): ~40 s con 500 personas, ~80 s con 1,000. */
function duracionEstimada(n: number): string {
  if (n <= 200) return "unos 20 segundos";
  if (n <= 500) return "menos de un minuto";
  return "un par de minutos";
}

export function FormularioPolitica(props: {
  empresaId: number;
  escenarios: Escenario[];
  areas: string[];
  trabajadores: TrabajadorBase[];
}) {
  const [estado, accion, pendiente] = useActionState(compararPolitica.bind(null, props.empresaId), {});
  const [modo, setModo] = useState<"predefinido" | "propia">("predefinido");
  const [escenario, setEscenario] = useState(props.escenarios[0]?.nombre ?? "");
  const elegido = props.escenarios.find((e) => e.nombre === escenario);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>¿Qué horario quieres probar?</CardTitle>
          <CardDescription>
            {modo === "propia"
              ? "Nadie empeora: el optimizador solo cambia la hora o los días en casa de quien ahorra al menos 30 minutos " +
                "de tráfico al mes, dentro de su ventana de entrada."
              : "Un escenario aplica la misma regla a todos: alguien puede perder tiempo, y el resultado lo avisa. " +
                "Para que nadie empeore, usa una política propia."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {/* onSubmit en vez de action={…}: con action, React reinicia el formulario al terminar y se perderían
              los valores elegidos (mínimos, teletrabajo) justo cuando el usuario quiere ajustarlos */}
          <form
            className="space-y-5"
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              const datos = new FormData(e.currentTarget);
              startTransition(() => accion(datos));
            }}
          >
            <fieldset className="flex flex-wrap gap-2" aria-label="Tipo de política">
              {([["predefinido", "Escenario predefinido"], ["propia", "Política propia"]] as const).map(([valor, texto]) => (
                <label key={valor}
                  className={cn("cursor-pointer rounded-md border px-3 py-1.5 text-sm",
                    modo === valor ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted")}>
                  <input type="radio" name="modo" value={valor} checked={modo === valor} onChange={() => setModo(valor)}
                    className="sr-only" />
                  {texto}
                </label>
              ))}
            </fieldset>

            {modo === "predefinido" ? (
              <div className="max-w-md space-y-1.5">
                <Label htmlFor="escenario">Escenario</Label>
                <select id="escenario" name="escenario" className={selector} value={escenario}
                  onChange={(e) => setEscenario(e.target.value)}>
                  {props.escenarios.map((e) => <option key={e.nombre} value={e.nombre}>{e.titulo}</option>)}
                </select>
                {elegido && <p className="text-xs text-muted-foreground">{elegido.descripcion}</p>}
              </div>
            ) : (
              <div className="space-y-5">
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="cambio_max_min">Cambio máximo de hora</Label>
                    <select id="cambio_max_min" name="cambio_max_min" className={selector} defaultValue="">
                      <option value="">Sin límite (dentro de su ventana)</option>
                      <option value="30">30 minutos</option>
                      <option value="60">1 hora</option>
                      <option value="90">1 h 30 min</option>
                      <option value="120">2 horas</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="paso_min">Horas de entrada cada</Label>
                    <select id="paso_min" name="paso_min" className={selector} defaultValue="30">
                      <option value="15">15 minutos</option>
                      <option value="30">30 minutos</option>
                      <option value="60">1 hora</option>
                    </select>
                  </div>
                  <label className="flex items-center gap-2 self-end pb-2 text-sm">
                    <input type="checkbox" name="usar_teletrabajo" className="size-4" />
                    Usar los días de teletrabajo permitidos
                  </label>
                </div>

                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-medium">Mínimo de cada área presente a las</span>
                    <Input name="hora_minimo" defaultValue="09:00" className="h-8 w-20" aria-label="Hora del mínimo"
                      aria-invalid={estado.campos?.hora_minimo ? true : undefined} />
                  </div>
                  <Errores estado={estado} campo="hora_minimo" />
                  <div className="overflow-x-auto rounded-md border">
                    <table className="w-full text-sm">
                      <thead className="bg-muted/50 text-left text-xs text-muted-foreground">
                        <tr>
                          <th className="px-3 py-2 font-medium">Área</th>
                          <th className="px-3 py-2 font-medium">Mínimo presente (%)</th>
                          <th className="px-3 py-2 font-medium">Conserva su horario</th>
                        </tr>
                      </thead>
                      <tbody>
                        {props.areas.map((a) => (
                          <tr key={a} className="border-t">
                            <td className="px-3 py-1.5">
                              {a}
                              <input type="hidden" name="area" value={a} />
                            </td>
                            <td className="px-3 py-1.5">
                              <Input name={`minimo:${a}`} type="number" min={0} max={100} step={5} placeholder="Sin mínimo"
                                className="h-8 w-32" aria-label={`Mínimo presente de ${a} (%)`} />
                            </td>
                            <td className="px-3 py-1.5">
                              <input type="checkbox" name={`fija:${a}`} className="size-4" aria-label={`${a} conserva su horario`} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <Errores estado={estado} campo="minimos" />
                  <p className="text-xs text-muted-foreground">
                    Si un mínimo no se puede cumplir sin empeorar a nadie, el resultado lo avisa en vez de forzarlo.
                  </p>
                </div>
              </div>
            )}

            {estado.error && <Aviso tipo="error">{estado.error}</Aviso>}
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={pendiente}>{pendiente ? "Calculando…" : "Comparar con el horario actual"}</Button>
              {pendiente && (
                <span className="text-sm text-muted-foreground" role="status">
                  Probando horarios con el pronóstico de tráfico; puede tardar {duracionEstimada(props.trabajadores.length)}.
                </span>
              )}
            </div>
          </form>
        </CardContent>
      </Card>

      {estado.comparacion && !pendiente && (
        <ResultadoPolitica empresaId={props.empresaId} comparacion={estado.comparacion} trabajadores={props.trabajadores} />
      )}
    </div>
  );
}
