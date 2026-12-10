"use client";

import { Aviso } from "@/components/aviso";
import { Button } from "@/components/ui/button";

/** Si la API no responde (caída o tiempo agotado), un mensaje entendible en vez de la traza. */
export default function ErrorEmpresa({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="space-y-3">
      <Aviso tipo="error">No pudimos conectar con el servidor de análisis. Revisa que la API esté encendida e intenta de nuevo.</Aviso>
      <Button variant="outline" size="sm" onClick={() => retry()}>Reintentar</Button>
    </div>
  );
}
