import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Aviso } from "@/components/aviso";
import { FormularioPolitica } from "@/components/optimizar/formulario-politica";
import { api, apiPublica, mensajeApi } from "@/lib/api";

async function Optimizar({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const ruta = { params: { path: { empresa_id: id } } };
  const [trabajadores, escenarios] = await Promise.all([
    (await api()).GET("/empresas/{empresa_id}/trabajadores", ruta),
    apiPublica().GET("/escenarios-predefinidos"),
  ]);
  if (trabajadores.response.status === 404) notFound();
  if (!trabajadores.data) return <Aviso tipo="error">{mensajeApi(trabajadores.response, trabajadores.error)}</Aviso>;
  if (trabajadores.data.length === 0) {
    return (
      <Aviso>
        Esta empresa todavía no tiene planilla.{" "}
        <Link href={`/empresas/nueva?empresa=${id}`} className="underline underline-offset-4">Cárgala aquí</Link>{" "}
        para probar horarios.
      </Aviso>
    );
  }
  const areas = [...new Set(trabajadores.data.map((t) => t.area))].sort();
  return (
    <FormularioPolitica
      empresaId={id}
      escenarios={escenarios.data ?? []}
      areas={areas}
      trabajadores={trabajadores.data.map((t) => ({
        id: t.id, codigo: t.codigo, zona: t.zona, area: t.area, hora_entrada: t.hora_entrada,
        dias_teletrabajo: t.dias_teletrabajo_actuales ?? 0,
      }))}
    />
  );
}

export default function PaginaOptimizar({ params }: PageProps<"/empresas/[id]/optimizar">) {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-xl border bg-muted" />}>
      <Optimizar params={params} />
    </Suspense>
  );
}
