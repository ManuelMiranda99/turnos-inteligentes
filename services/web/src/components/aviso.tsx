import { CircleAlert, Info, TriangleAlert } from "lucide-react";

import { cn } from "@/lib/utils";

const estilos = {
  advertencia: { icono: TriangleAlert, clase: "border-amber-300 bg-amber-50 text-amber-950", etiqueta: "Advertencia" },
  error: { icono: CircleAlert, clase: "border-red-300 bg-red-50 text-red-950", etiqueta: "Error" },
  info: { icono: Info, clase: "border-border bg-muted/50 text-foreground", etiqueta: "Nota" },
} as const;

/** Mensaje con ícono y etiqueta (el color nunca va solo). Nunca muestra trazas de la API. */
export function Aviso({ tipo = "info", children, className }:
  { tipo?: keyof typeof estilos; children: React.ReactNode; className?: string }) {
  const { icono: Icono, clase, etiqueta } = estilos[tipo];
  return (
    <div role={tipo === "error" ? "alert" : "status"} className={cn("flex gap-2 rounded-lg border px-3 py-2 text-sm", clase, className)}>
      <Icono className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>
        <span className="sr-only">{etiqueta}: </span>
        {children}
      </div>
    </div>
  );
}
