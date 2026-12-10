import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Navegacion } from "@/components/navegacion";
import "./globals.css";

export const metadata: Metadata = {
  title: "Turnos Inteligentes",
  description:
    "Cuánto le cuesta el tráfico de la Ciudad de Guatemala a tu planilla y qué horarios escalonados o días de teletrabajo lo reducen.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className="h-full antialiased">
      <body className="flex min-h-full flex-col bg-background text-foreground">
        <header className="border-b">
          <div className="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4">
            <Link href="/" className="font-heading text-base font-semibold tracking-tight">
              Turnos Inteligentes
            </Link>
            <Suspense fallback={<div className="h-8" />}>
              <Navegacion />
            </Suspense>
          </div>
        </header>
        <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">{children}</main>
        <footer className="border-t py-4 text-center text-xs text-muted-foreground">
          Rutas con OSRM y mapas © OpenStreetMap contributors. Datos de trabajadores sin nombres: solo código y zona.
        </footer>
      </body>
    </html>
  );
}
