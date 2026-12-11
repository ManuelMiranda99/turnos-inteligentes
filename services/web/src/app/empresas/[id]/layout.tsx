import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { PestanasEmpresa } from "@/components/pestanas-empresa";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";

async function Encabezado({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const { data: e } = await (await api()).GET("/empresas/{empresa_id}", { params: { path: { empresa_id: id } } });
  // Sin acceso, la API responde 404 igual que si no existiera (D-19)
  if (!e) notFound();
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="font-heading text-2xl font-semibold tracking-tight">{e.nombre}</h1>
        {e.publica && <Badge variant="secondary">Demostración · solo lectura</Badge>}
        <span className="text-sm text-muted-foreground">{e.n_trabajadores} trabajadores</span>
        {!e.publica && (
          <Link href={`/empresas/nueva?empresa=${id}`} className="text-sm underline underline-offset-4">
            {e.n_trabajadores === 0 ? "Cargar planilla" : "Reemplazar planilla"}
          </Link>
        )}
      </div>
      <PestanasEmpresa id={id} />
    </div>
  );
}

export default function LayoutEmpresa({ children, params }: LayoutProps<"/empresas/[id]">) {
  return (
    <div className="space-y-6">
      <Suspense fallback={<div className="h-[88px]" />}>
        <Encabezado params={params} />
      </Suspense>
      {children}
    </div>
  );
}
