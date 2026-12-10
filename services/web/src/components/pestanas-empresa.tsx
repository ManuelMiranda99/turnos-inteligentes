"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

/** Pestañas de una empresa: diagnóstico, antes/después y agente. */
export function PestanasEmpresa({ id }: { id: number }) {
  const ruta = usePathname();
  const base = `/empresas/${id}`;
  const pestanas = [
    { href: base, texto: "Diagnóstico" },
    { href: `${base}/optimizar`, texto: "Antes / después" },
    { href: `${base}/agente`, texto: "Agente" },
  ];
  return (
    <nav className="flex gap-1 border-b text-sm" aria-label="Secciones de la empresa">
      {pestanas.map((p) => {
        const activa = ruta === p.href;
        return (
          <Link
            key={p.href}
            href={p.href}
            aria-current={activa ? "page" : undefined}
            className={cn(
              "-mb-px border-b-2 px-3 py-2 transition-colors",
              activa ? "border-primary font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {p.texto}
          </Link>
        );
      })}
    </nav>
  );
}
