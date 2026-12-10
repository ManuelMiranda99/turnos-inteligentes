"use client";

import { ArrowRight } from "lucide-react";

import type { Comparacion } from "@/app/empresas/[id]/optimizar/acciones";
import { Aviso } from "@/components/aviso";
import { Ayuda, DEFINICION_COLCHON } from "@/components/ayuda";
import { BarrasHoras, type FilaBarras } from "@/components/graficas/barras-horas";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { components } from "@/lib/api-tipos";
import { horas, minutos, quetzales } from "@/lib/formato";

export type TrabajadorBase = {
  id: number;
  codigo: string;
  zona: string;
  area: string;
  hora_entrada: string;
  dias_teletrabajo: number;
};

/** Una fila de la propuesta: lo que se descarga en CSV. */
export type FilaPropuesta = {
  codigo: string;
  zona: string;
  area: string;
  hora_actual: string;
  hora_nueva: string;
  teletrabajo_actual: number;
  teletrabajo_nuevo: number;
  ahorro_horas_mes: number | null;
};

type Asignacion = { hora_entrada?: string; dias_teletrabajo?: number; ahorro_horas_mes?: number };

function propuesta(c: Comparacion, trabajadores: TrabajadorBase[]): FilaPropuesta[] {
  const asignacion = c.asignacion as Record<string, Asignacion>;
  return trabajadores.map((t) => {
    const a = asignacion[String(t.id)] ?? {};
    return {
      codigo: t.codigo,
      zona: t.zona,
      area: t.area,
      hora_actual: t.hora_entrada,
      hora_nueva: a.hora_entrada ?? t.hora_entrada,
      teletrabajo_actual: t.dias_teletrabajo,
      teletrabajo_nuevo: a.dias_teletrabajo ?? t.dias_teletrabajo,
      ahorro_horas_mes: a.ahorro_horas_mes ?? null,
    };
  });
}

/** El rango p25–p75 del ahorro puede venir invertido (el ahorro en el p25 puede ser mayor): de menor a mayor. */
function rangoOrdenado(a: number | null | undefined, b: number | null | undefined, f: (n: number) => string) {
  if (a == null || b == null) return null;
  return `${f(Math.min(a, b))} – ${f(Math.max(a, b))}`;
}

/** Cuartiles en su orden (1 → 4) para comparar; zonas de mayor a menor ahorro. */
function equidad(grupos: components["schemas"]["GrupoEquidad"][], maximo?: number): FilaBarras[] {
  const orden = maximo ? [...grupos].sort((x, y) => y.ahorro_horas_mes - x.ahorro_horas_mes).slice(0, maximo) : grupos;
  return orden
    .map((g) => ({
      grupo: g.grupo,
      horas: g.ahorro_horas_mes,
      personas: g.n,
      nota: g.fraccion_del_ahorro != null ? `${Math.round(g.fraccion_del_ahorro * 100)} % del ahorro` : undefined,
    }));
}

function Cifra({ titulo, children, detalle, ayuda }:
  { titulo: string; children: React.ReactNode; detalle?: React.ReactNode; ayuda?: string }) {
  return (
    <Card size="sm" className="overflow-visible">
      <CardHeader>
        <CardDescription className="flex items-center gap-1">{titulo}{ayuda && <Ayuda texto={ayuda} />}</CardDescription>
        <CardTitle className="text-2xl tabular-nums">{children}</CardTitle>
        {detalle && <p className="text-xs text-muted-foreground tabular-nums">{detalle}</p>}
      </CardHeader>
    </Card>
  );
}

export function ResultadoPolitica({ empresaId, comparacion: c, trabajadores }:
  { empresaId: number; comparacion: Comparacion; trabajadores: TrabajadorBase[] }) {
  const filas = propuesta(c, trabajadores);
  const cambian = filas
    .filter((f) => f.hora_nueva !== f.hora_actual || f.teletrabajo_nuevo !== f.teletrabajo_actual)
    .sort((a, b) => (b.ahorro_horas_mes ?? 0) - (a.ahorro_horas_mes ?? 0));
  const ahorro = c.ahorro_horas_mes ?? 0;
  // La advertencia de concentración ya llega en `advertencias`; se muestra aparte, junto a la equidad
  const concentracion = c.advertencias.filter((a) => a.includes("cuartil"));
  const otras = c.advertencias.filter((a) => !a.includes("cuartil"));

  return (
    <section className="space-y-6" aria-label="Resultado">
      <div className="rounded-xl border bg-muted/30 p-5">
        <p className="text-sm text-muted-foreground">{c.nombre}</p>
        <p className="font-heading text-4xl font-semibold tracking-tight tabular-nums">
          {ahorro > 0 ? `${horas(ahorro)} al mes devueltas a la planilla` : "Este horario no devuelve horas a la planilla"}
        </p>
        {ahorro > 0 && (
          <p className="mt-1 text-sm text-muted-foreground tabular-nums">
            Equivalen a {quetzales(c.ahorro_mes_q)} al mes
            {rangoOrdenado(c.ahorro_horas_mes_p25, c.ahorro_horas_mes_p75, horas) &&
              ` · rango probable ${rangoOrdenado(c.ahorro_horas_mes_p25, c.ahorro_horas_mes_p75, horas)}`}
            {` · ${c.n_cambios} ${c.n_cambios === 1 ? "persona cambia" : "personas cambian"} de horario o de días en casa`}
          </p>
        )}
      </div>

      {otras.length > 0 && <div className="space-y-2">{otras.map((a) => <Aviso key={a} tipo="advertencia">{a}</Aviso>)}</div>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Cifra titulo="Horas de tráfico al mes" detalle={`${horas(c.base_horas_mes - c.escenario_horas_mes)} menos`}>
          <span className="inline-flex items-center gap-2">
            {horas(c.base_horas_mes)} <ArrowRight className="size-4 text-muted-foreground" aria-label="pasa a" /> {horas(c.escenario_horas_mes)}
          </span>
        </Cifra>
        <Cifra titulo="Colchón de salida medio" ayuda={DEFINICION_COLCHON} detalle="Antes → después">
          <span className="inline-flex items-center gap-2">
            {minutos(c.colchon_base_min)} <ArrowRight className="size-4 text-muted-foreground" aria-label="pasa a" /> {minutos(c.colchon_escenario_min)}
          </span>
        </Cifra>
        <Cifra titulo="Ahorro por escalonar" ayuda="Lo que da solo mover la hora de entrada, con los días en casa de hoy.">
          {horas(c.ahorro_por_escalonar_horas)}
        </Cifra>
        <Cifra titulo="Ahorro por teletrabajo"
          ayuda="Lo que dan los días extra en casa. Las horas de viaje sin tráfico que se evitan van aparte."
          detalle={c.horas_viaje_evitadas_mes ? `Además, ${horas(c.horas_viaje_evitadas_mes)} de viaje evitadas` : undefined}>
          {horas(c.ahorro_por_teletrabajo_horas)}
        </Cifra>
      </div>

      {c.equidad && ahorro > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>¿A quién le llega el ahorro?</CardTitle>
            <CardDescription>
              Horas al mes ahorradas por cuartil de salario (cuartil 1 = salarios más bajos) y por zona. Si fuera parejo,
              cada cuartil se llevaría 25 %.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {concentracion.map((a) => <Aviso key={a} tipo="advertencia">{a}</Aviso>)}
            <div className="grid gap-6 lg:grid-cols-2">
              <div>
                <h3 className="mb-2 text-sm font-medium">Por cuartil de salario</h3>
                <BarrasHoras filas={equidad(c.equidad.por_cuartil_salario)} anchoEtiqueta={200} />
              </div>
              <div>
                <h3 className="mb-2 text-sm font-medium">Por zona (las 8 con más ahorro)</h3>
                <BarrasHoras filas={equidad(c.equidad.por_zona, 8)} anchoEtiqueta={170} />
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle>Quién cambia ({cambian.length})</CardTitle>
            <CardDescription>Ordenado por horas ahorradas. El CSV trae a toda la planilla con su horario propuesto.</CardDescription>
          </div>
          <form method="post" action={`/empresas/${empresaId}/optimizar/propuesta.csv`}>
            <input type="hidden" name="filas" value={JSON.stringify(filas)} />
            <Button type="submit" variant="outline" size="sm">Descargar la propuesta (CSV)</Button>
          </form>
        </CardHeader>
        <CardContent>
          {cambian.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nadie cambia: ningún horario permitido ahorra al menos 30 minutos al mes.</p>
          ) : (
            <div className="max-h-[480px] overflow-y-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Código</TableHead>
                    <TableHead>Zona</TableHead>
                    <TableHead>Área</TableHead>
                    <TableHead>Entrada</TableHead>
                    <TableHead>Días en casa</TableHead>
                    <TableHead className="text-right">Horas ahorradas/mes</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {cambian.map((f) => (
                    <TableRow key={f.codigo}>
                      <TableCell className="font-mono text-xs">{f.codigo}</TableCell>
                      <TableCell>{f.zona}</TableCell>
                      <TableCell>{f.area}</TableCell>
                      <TableCell className="tabular-nums">
                        {f.hora_nueva === f.hora_actual ? f.hora_actual : <>{f.hora_actual} → <strong>{f.hora_nueva}</strong></>}
                      </TableCell>
                      <TableCell className="tabular-nums">
                        {f.teletrabajo_nuevo === f.teletrabajo_actual ? f.teletrabajo_actual
                          : <>{f.teletrabajo_actual} → <strong>{f.teletrabajo_nuevo}</strong></>}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{horas(f.ahorro_horas_mes)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  );
}
