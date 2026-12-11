import { Suspense } from "react";

import { AsistenteAlta } from "@/components/asistente-alta";
import { api, apiPublica } from "@/lib/api";

/** `?empresa=<id>`: carga o reemplaza la planilla de una empresa propia que ya existe (empieza en el paso 2). */
async function Asistente({ searchParams }: { searchParams: PageProps<"/empresas/nueva">["searchParams"] }) {
  const { empresa } = await searchParams;
  const id = Number(typeof empresa === "string" ? empresa : NaN);
  const [sedes, existente] = await Promise.all([
    apiPublica().GET("/empresas/sedes-de-prueba"),
    Number.isInteger(id) && id > 0
      ? (await api()).GET("/empresas/{empresa_id}", { params: { path: { empresa_id: id } } }).then((r) => r.data)
      : Promise.resolve(undefined),
  ]);
  const propia = existente && !existente.publica ? existente : undefined;
  return (
    <>
      {propia && <p className="text-sm text-muted-foreground">Planilla de «{propia.nombre}»: la nueva reemplaza a la actual.</p>}
      <AsistenteAlta sedesDePrueba={sedes.data ?? []} existente={propia} />
    </>
  );
}

export default function NuevaEmpresa({ searchParams }: PageProps<"/empresas/nueva">) {
  return (
    <div className="space-y-6">
      <h1 className="font-heading text-2xl font-semibold tracking-tight">Empresa y planilla</h1>
      <Suspense fallback={<p className="text-sm text-muted-foreground">Cargando…</p>}>
        <Asistente searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
