import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api";
import { leerToken } from "@/lib/sesion";

/** Lee la sesión en el servidor: con cuenta, "Mis empresas" y "Salir"; sin cuenta, demo, entrar y registro. */
export async function Navegacion() {
  const conToken = Boolean(await leerToken());
  const yo = conToken ? (await (await api()).GET("/auth/yo")).data : undefined;

  if (yo) {
    return (
      <nav className="flex items-center gap-2 text-sm">
        <span className="hidden text-muted-foreground sm:inline">{yo.nombre_organizacion}</span>
        <Link href="/empresas" className={buttonVariants({ variant: "ghost", size: "sm" })}>
          Mis empresas
        </Link>
        <a href="/salir" className={buttonVariants({ variant: "outline", size: "sm" })}>
          Salir
        </a>
      </nav>
    );
  }
  return (
    <nav className="flex items-center gap-2 text-sm">
      <a href="/demo" className={buttonVariants({ variant: "ghost", size: "sm" })}>
        Ver la demo
      </a>
      <Link href="/entrar" className={buttonVariants({ variant: "ghost", size: "sm" })}>
        Entrar
      </Link>
      <Link href="/registro" className={buttonVariants({ size: "sm" })}>
        Crear cuenta
      </Link>
    </nav>
  );
}
