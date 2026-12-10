import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Mapa } from "@/components/mapa";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

async function Empresa({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const cliente = await api();
  const ruta = { params: { path: { empresa_id: id } } };
  const [empresa, trabajadores] = await Promise.all([
    cliente.GET("/empresas/{empresa_id}", ruta),
    cliente.GET("/empresas/{empresa_id}/trabajadores", ruta),
  ]);
  // Sin acceso, la API responde 404 igual que si no existiera (D-19)
  if (!empresa.data) notFound();
  const e = empresa.data;
  const lista = trabajadores.data ?? [];
  const zonas = new Map<string, number>();
  for (const t of lista) zonas.set(t.zona, (zonas.get(t.zona) ?? 0) + 1);
  const aproximadas = lista.filter((t) => t.ubicacion_aproximada).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="font-heading text-2xl font-semibold tracking-tight">{e.nombre}</h1>
        {e.publica && <Badge variant="secondary">Demostración · solo lectura</Badge>}
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader>
            <CardDescription>Trabajadores</CardDescription>
            <CardTitle className="text-3xl tabular-nums">{e.n_trabajadores}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Zonas de residencia</CardDescription>
            <CardTitle className="text-3xl tabular-nums">{zonas.size}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Con ubicación aproximada por zona</CardDescription>
            <CardTitle className="text-3xl tabular-nums">{aproximadas}</CardTitle>
          </CardHeader>
        </Card>
      </div>
      <Mapa sede={{ lat: e.lat, lon: e.lon }} puntos={lista.map((t) => ({ lat: t.lat, lon: t.lon, aproximada: t.ubicacion_aproximada }))} alto={420} />
      {zonas.size > 0 && (
        <p className="text-sm text-muted-foreground">
          {[...zonas.entries()]
            .sort((a, b) => b[1] - a[1])
            .map(([z, c]) => `${z}: ${c}`)
            .join(" · ")}
        </p>
      )}
      <p className="text-sm text-muted-foreground">
        Diagnóstico, optimizador, escenarios y agente: próximamente en esta página.
      </p>
    </div>
  );
}

export default function PaginaEmpresa({ params }: PageProps<"/empresas/[id]">) {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Cargando…</p>}>
      <Empresa params={params} />
    </Suspense>
  );
}
