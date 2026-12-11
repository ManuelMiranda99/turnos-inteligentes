"use client";

import Link from "next/link";
import { useState, useTransition } from "react";

import { crearEmpresa, subirPlanilla, usarDatosPrueba, type ResultadoPlanilla } from "@/app/acciones";
import { Mapa } from "@/components/mapa";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type Sede = { nombre: string; lat: number; lon: number };
const PASOS = ["Sede", "Planilla", "Listo"] as const;

function Pasos({ actual }: { actual: number }) {
  return (
    <ol className="flex gap-2 text-sm" aria-label="Pasos">
      {PASOS.map((p, i) => (
        <li key={p} aria-current={i + 1 === actual ? "step" : undefined}>
          <Badge variant={i + 1 === actual ? "default" : i + 1 < actual ? "secondary" : "outline"}>
            {i + 1}. {p}
          </Badge>
        </li>
      ))}
    </ol>
  );
}

function Aviso({ children }: { children: React.ReactNode }) {
  return (
    <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm text-destructive">
      {children}
    </p>
  );
}

/** `existente`: empresa ya creada (p. ej. sin planilla, o para reemplazarla): el asistente empieza en el paso 2. */
export function AsistenteAlta({ sedesDePrueba, existente }:
  { sedesDePrueba: Sede[]; existente?: { id: number; nombre: string; lat: number; lon: number } }) {
  const [paso, setPaso] = useState(existente ? 2 : 1);
  const [nombre, setNombre] = useState(existente?.nombre ?? "");
  const [punto, setPunto] = useState<{ lat: number; lon: number } | null>(
    existente ? { lat: existente.lat, lon: existente.lon } : null);
  const [empresaId, setEmpresaId] = useState<number | undefined>(existente?.id);
  const [error, setError] = useState<string>();
  const [planilla, setPlanilla] = useState<ResultadoPlanilla>();
  const [n, setN] = useState(100);
  const [semilla, setSemilla] = useState(42);
  const [pendiente, iniciar] = useTransition();

  const crear = () =>
    iniciar(async () => {
      setError(undefined);
      if (!punto) return setError("Haz clic en el mapa para ubicar la sede o elige una sede de prueba.");
      const r = await crearEmpresa({ nombre, lat: punto.lat, lon: punto.lon });
      if (r.error || r.id === undefined) return setError(r.error);
      setEmpresaId(r.id);
      setPaso(2);
    });

  const cargar = (accion: () => Promise<ResultadoPlanilla>) =>
    iniciar(async () => {
      setError(undefined);
      const r = await accion();
      setPlanilla(r);
      if (!r.ok && r.error) setError(r.error);
    });

  return (
    <div className="space-y-6">
      <Pasos actual={paso} />

      {paso === 1 && (
        <Card>
          <CardHeader>
            <CardTitle>¿Dónde está la sede?</CardTitle>
            <CardDescription>Haz clic en el mapa para marcarla, o elige una sede de prueba.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="nombre">Nombre de la sede</Label>
              <Input id="nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Oficinas centrales" />
            </div>
            <div className="flex flex-wrap gap-2">
              {sedesDePrueba.map((s) => (
                <Button
                  key={s.nombre}
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setPunto({ lat: s.lat, lon: s.lon });
                    if (!nombre) setNombre(s.nombre);
                  }}
                >
                  {s.nombre}
                </Button>
              ))}
            </div>
            <Mapa sede={punto} alHacerClic={(lat, lon) => setPunto({ lat, lon })} />
            <p className="text-sm text-muted-foreground tabular-nums">
              {punto ? `Sede en ${punto.lat.toFixed(4)}, ${punto.lon.toFixed(4)}` : "Sin ubicar todavía."}
            </p>
            {error && <Aviso>{error}</Aviso>}
            <Button onClick={crear} disabled={pendiente || !nombre.trim()}>
              {pendiente ? "Creando…" : "Siguiente: planilla"}
            </Button>
          </CardContent>
        </Card>
      )}

      {paso === 2 && empresaId !== undefined && (
        <Card>
          <CardHeader>
            <CardTitle>Carga la planilla</CardTitle>
            <CardDescription>
              Un CSV con código, zona, salario y hora de entrada por persona; sin nombres. Latitud y longitud son
              opcionales: si faltan, se usa un punto dentro de la zona.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <form
              className="space-y-3"
              action={(datos) => cargar(() => subirPlanilla(empresaId, datos))}
            >
              <a href="/plantilla.csv" className={buttonVariants({ variant: "outline", size: "sm" })} download>
                Descargar plantilla
              </a>
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="archivo">Archivo CSV</Label>
                  <Input id="archivo" name="archivo" type="file" accept=".csv,text/csv" required />
                </div>
                <Button type="submit" disabled={pendiente}>
                  {pendiente ? "Cargando…" : "Subir planilla"}
                </Button>
              </div>
            </form>

            <div className="flex flex-wrap items-end gap-3 border-t pt-4">
              <div className="space-y-1.5">
                <Label htmlFor="n">Trabajadores de prueba</Label>
                <Input id="n" type="number" min={1} max={1000} value={n} onChange={(e) => setN(Number(e.target.value))} className="w-28" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="semilla">Semilla</Label>
                <Input id="semilla" type="number" value={semilla} onChange={(e) => setSemilla(Number(e.target.value))} className="w-24" />
              </div>
              <Button variant="secondary" disabled={pendiente} onClick={() => cargar(() => usarDatosPrueba(empresaId, n, semilla))}>
                Usar datos de prueba
              </Button>
            </div>

            {error && <Aviso>{error}</Aviso>}

            {planilla && !planilla.ok && planilla.errores && (
              <div className="space-y-2">
                <Aviso>La planilla tiene {planilla.errores.length} error(es); no se importó nada. Corrígelos y vuelve a subirla.</Aviso>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-20">Fila</TableHead>
                      <TableHead className="w-40">Columna</TableHead>
                      <TableHead>Problema</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {planilla.errores.map((e, i) => (
                      <TableRow key={i}>
                        <TableCell className="tabular-nums">{e.fila}</TableCell>
                        <TableCell className="font-mono text-xs">{e.campo || "—"}</TableCell>
                        <TableCell className="whitespace-normal">{e.mensaje}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}

            {planilla?.ok && (
              <div className="space-y-3">
                <p className="text-sm">
                  <strong>{planilla.importados}</strong> trabajadores cargados.{" "}
                  {planilla.puntos.some((p) => p.aproximada) && (
                    <span className="text-muted-foreground">En gris, ubicación aproximada por zona.</span>
                  )}
                </p>
                <Mapa sede={punto} puntos={planilla.puntos} />
                <Button onClick={() => setPaso(3)}>Continuar</Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {paso === 3 && empresaId !== undefined && (
        <Card>
          <CardHeader>
            <CardTitle>¡Listo!</CardTitle>
            <CardDescription>
              «{nombre}» ya tiene su planilla. Desde su página verás el diagnóstico y las propuestas de horario.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link href={`/empresas/${empresaId}`} className={buttonVariants()}>
              Ir a la empresa
            </Link>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
