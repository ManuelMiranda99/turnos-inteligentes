import { Suspense } from "react";

import { AsistenteAlta } from "@/components/asistente-alta";
import { apiPublica } from "@/lib/api";

async function Asistente() {
  const { data } = await apiPublica().GET("/empresas/sedes-de-prueba");
  return <AsistenteAlta sedesDePrueba={data ?? []} />;
}

export default function NuevaEmpresa() {
  return (
    <div className="space-y-6">
      <h1 className="font-heading text-2xl font-semibold tracking-tight">Nueva empresa</h1>
      <Suspense fallback={<p className="text-sm text-muted-foreground">Cargando…</p>}>
        <Asistente />
      </Suspense>
    </div>
  );
}
