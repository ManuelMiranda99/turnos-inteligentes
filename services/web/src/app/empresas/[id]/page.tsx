import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Aviso } from "@/components/aviso";
import { Ayuda, DEFINICION_COLCHON } from "@/components/ayuda";
import { BarrasHoras, type FilaBarras } from "@/components/graficas/barras-horas";
import { Mapa, type CorredorMapa, type PuntoMapa } from "@/components/mapa";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, mensajeApi } from "@/lib/api";
import type { components } from "@/lib/api-tipos";
import { corredores, diagnostico } from "@/lib/cache-demo";
import { AZUL_SECUENCIAL, GRIS_SIN_DATO, NARANJA_CORREDOR } from "@/lib/colores";
import { horas, minutos, porcentaje, quetzales, rango } from "@/lib/formato";

type FilaDiagnostico = components["schemas"]["DiagnosticoTrabajador"];

/** Suma horas y cuenta personas por grupo; deja los `maximo − 1` mayores y junta el resto en "Otras". */
function porGrupo(filas: FilaDiagnostico[], clave: (f: FilaDiagnostico) => string, maximo = 10): FilaBarras[] {
  const grupos = new Map<string, FilaBarras>();
  for (const f of filas) {
    const g = grupos.get(clave(f)) ?? { grupo: clave(f), horas: 0, personas: 0 };
    g.horas += f.horas_mes ?? 0;
    g.personas += 1;
    grupos.set(g.grupo, g);
  }
  const orden = [...grupos.values()].sort((a, b) => b.horas - a.horas);
  if (orden.length <= maximo) return orden;
  const resto = orden.slice(maximo - 1);
  return [
    ...orden.slice(0, maximo - 1),
    { grupo: `Otras (${resto.length})`, horas: resto.reduce((s, g) => s + g.horas, 0), personas: resto.reduce((s, g) => s + g.personas, 0) },
  ];
}

/** Cuartiles de las horas de quienes tienen dato: cortes para los 4 tonos del mapa. */
function cortes(valores: number[]): [number, number, number] | null {
  const v = valores.filter((x) => x > 0).sort((a, b) => a - b);
  if (v.length < 4) return null;
  const q = (p: number) => Math.round(v[Math.floor(p * (v.length - 1))] * 10) / 10;
  return [q(0.25), q(0.5), q(0.75)];
}

function colorHoras(h: number | null | undefined, c: [number, number, number] | null): string {
  if (h == null || !c) return GRIS_SIN_DATO;
  return AZUL_SECUENCIAL[h <= c[0] ? 0 : h <= c[1] ? 1 : h <= c[2] ? 2 : 3];
}

function Cifra({ titulo, valor, detalle, ayuda }: { titulo: string; valor: string; detalle?: string | null; ayuda?: string }) {
  return (
    // overflow-visible: que el tooltip de la ayuda no se recorte
    <Card className="overflow-visible">
      <CardHeader>
        <CardDescription className="flex items-center gap-1">
          {titulo}
          {ayuda && <Ayuda texto={ayuda} />}
        </CardDescription>
        <CardTitle className="text-3xl tabular-nums">{valor}</CardTitle>
        {detalle && <p className="text-xs text-muted-foreground tabular-nums">{detalle}</p>}
      </CardHeader>
    </Card>
  );
}

async function Diagnostico({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const cliente = await api();
  const ruta = { params: { path: { empresa_id: id } } };
  const [empresa, trabajadores, geometria] = await Promise.all([
    cliente.GET("/empresas/{empresa_id}", ruta).then((r) => r.data),
    cliente.GET("/empresas/{empresa_id}/trabajadores", ruta),
    corredores().catch(() => []),
  ]);
  // Sin acceso, la API responde 404 igual que si no existiera (D-19)
  if (!empresa) notFound();
  // Solo la demo pública sale de la caché (lib/cache-demo.ts)
  const diag = await diagnostico(empresa);
  if (diag.response.status === 404) notFound();
  if (!diag.data) return <Aviso tipo="error">{mensajeApi(diag.response, diag.error, "No se pudo calcular el diagnóstico.")}</Aviso>;

  const { resumen: r, trabajadores: filas } = diag.data;
  if (r.n_trabajadores === 0) {
    return (
      <Aviso>
        Esta empresa todavía no tiene planilla.{" "}
        <Link href={`/empresas/nueva?empresa=${empresa.id}`} className="underline underline-offset-4">Cárgala aquí</Link>{" "}
        con un CSV o con datos de prueba.
      </Aviso>
    );
  }

  const ubicacion = new Map((trabajadores.data ?? []).map((t) => [t.id, t]));
  const aproximadas = (trabajadores.data ?? []).filter((t) => t.ubicacion_aproximada).length;
  const c = cortes(filas.filter((f) => f.cobertura !== "sin_cobertura").map((f) => f.horas_mes ?? 0));
  const puntos: PuntoMapa[] = filas.flatMap((f) => {
    const t = ubicacion.get(f.trabajador_id);
    if (!t) return [];
    const sinDato = f.cobertura === "sin_cobertura" || f.horas_mes == null;
    return [{
      lat: t.lat,
      lon: t.lon,
      color: sinDato ? GRIS_SIN_DATO : colorHoras(f.horas_mes, c),
      etiqueta: `${f.codigo} · ${f.zona} · ${f.area} · ${sinDato ? "no pasa por corredores medidos" : `${horas(f.horas_mes)} al mes`}` +
        (t.ubicacion_aproximada ? " · ubicación aproximada" : ""),
    }];
  });
  // /corredores no tiene esquema en el contrato: [{id, nombre, puntos: [[lat, lon], …]}] (app/routers/analisis.py)
  const lineas = geometria as CorredorMapa[];
  const masHoras = [...filas].sort((a, b) => (b.horas_mes ?? -1) - (a.horas_mes ?? -1));

  return (
    <div className="space-y-6">
      {(r.advertencias.length > 0 || aproximadas > 0) && (
        <div className="space-y-2">
          {r.advertencias.map((a) => <Aviso key={a} tipo="advertencia">{a}</Aviso>)}
          {aproximadas > 0 && (
            <Aviso tipo="advertencia">
              {aproximadas} trabajadores tienen ubicación aproximada (el centro de su zona): su ruta y sus horas son menos precisas.
            </Aviso>
          )}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Cifra titulo="Horas al mes perdidas en tráfico" valor={horas(r.horas_mes_total)}
          detalle={rango(r.horas_mes_total_p25, r.horas_mes_total_p75, horas) && `Rango probable ${rango(r.horas_mes_total_p25, r.horas_mes_total_p75, horas)}`}
          ayuda="Suma de la planilla: minutos de retraso por tráfico en ida y vuelta, en los días que cada persona va a la sede. Solo cuenta corredores medidos." />
        <Cifra titulo="Valor de esas horas" valor={quetzales(r.costo_mes_total_q)}
          detalle={rango(r.costo_mes_total_q_p25, r.costo_mes_total_q_p75, quetzales) && `Rango probable ${rango(r.costo_mes_total_q_p25, r.costo_mes_total_q_p75, quetzales)}`}
          ayuda="Cada hora vale el 50 % del salario por hora de la persona, más el combustible que se quema en el tráfico." />
        <Cifra titulo="Colchón de salida medio" valor={minutos(r.colchon_medio_min)} ayuda={DEFINICION_COLCHON}
          detalle="Para llegar a tiempo 3 de cada 4 días" />
        <Cifra titulo="Planilla con cobertura" valor={porcentaje(r.n_con_cobertura, r.n_trabajadores)}
          detalle={`${r.n_con_cobertura} de ${r.n_trabajadores} pasan por un corredor medido`}
          ayuda="Quienes no pasan por ninguno de los 5 corredores medidos suman 0 horas: el total es una cota inferior." />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Dónde viven y cuántas horas pierden</CardTitle>
          <CardDescription>Cada punto es un trabajador; las líneas naranjas son los corredores medidos.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Mapa sede={empresa ? { lat: empresa.lat, lon: empresa.lon } : null} puntos={puntos} corredores={lineas} alto={460} />
          <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="Leyenda del mapa">
            {c && ["≤ " + horas(c[0]), `${horas(c[0])} – ${horas(c[1])}`, `${horas(c[1])} – ${horas(c[2])}`, "> " + horas(c[2])].map((t, i) => (
              <li key={t} className="flex items-center gap-1.5">
                <span className="size-3 rounded-full" style={{ background: AZUL_SECUENCIAL[i] }} aria-hidden />
                {t} al mes
              </li>
            ))}
            <li className="flex items-center gap-1.5">
              <span className="size-3 rounded-full" style={{ background: GRIS_SIN_DATO }} aria-hidden />
              Sin corredor medido
            </li>
            <li className="flex items-center gap-1.5">
              <span className="h-1 w-4 rounded" style={{ background: NARANJA_CORREDOR }} aria-hidden />
              Corredor medido
            </li>
          </ul>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Horas al mes por zona de residencia</CardTitle>
          </CardHeader>
          <CardContent>
            <BarrasHoras filas={porGrupo(filas, (f) => f.zona)} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Horas al mes por área</CardTitle>
          </CardHeader>
          <CardContent>
            <BarrasHoras filas={porGrupo(filas, (f) => f.area)} />
          </CardContent>
        </Card>
      </div>

      <details className="rounded-lg border p-4">
        <summary className="cursor-pointer text-sm font-medium">Ver la tabla por trabajador ({filas.length})</summary>
        <Table className="mt-3">
          <TableHeader>
            <TableRow>
              <TableHead>Código</TableHead>
              <TableHead>Zona</TableHead>
              <TableHead>Área</TableHead>
              <TableHead>Entrada</TableHead>
              <TableHead className="text-right">Horas/mes</TableHead>
              <TableHead className="text-right">Q/mes</TableHead>
              <TableHead className="text-right">Colchón</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {masHoras.map((f) => (
              <TableRow key={f.trabajador_id}>
                <TableCell className="font-mono text-xs">{f.codigo}</TableCell>
                <TableCell>{f.zona}</TableCell>
                <TableCell>{f.area}</TableCell>
                <TableCell className="tabular-nums">{f.hora_entrada}</TableCell>
                <TableCell className="text-right tabular-nums">{f.cobertura === "sin_cobertura" ? "sin dato" : horas(f.horas_mes)}</TableCell>
                <TableCell className="text-right tabular-nums">{f.cobertura === "sin_cobertura" ? "—" : quetzales(f.costo_mes_q)}</TableCell>
                <TableCell className="text-right tabular-nums">{minutos(f.colchon_min)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </details>

      <p className="text-xs text-muted-foreground">
        Fuente del pronóstico: {r.fuente_pronostico}. Mes de 21 días hábiles. La empresa es pequeña frente al flujo:
        mover sus horarios no cambia el tráfico.
      </p>
    </div>
  );
}

function Cargando() {
  return (
    <div className="space-y-4" aria-busy>
      <p className="text-sm text-muted-foreground">Calculando el diagnóstico con el pronóstico de tráfico…</p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => <div key={i} className="h-28 animate-pulse rounded-xl border bg-muted" />)}
      </div>
      <div className="h-[460px] animate-pulse rounded-xl border bg-muted" />
    </div>
  );
}

export default function PaginaDiagnostico({ params }: PageProps<"/empresas/[id]">) {
  return (
    <Suspense fallback={<Cargando />}>
      <Diagnostico params={params} />
    </Suspense>
  );
}
