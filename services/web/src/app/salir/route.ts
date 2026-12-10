import { NextResponse } from "next/server";

import { COOKIE_SESION } from "@/lib/sesion";

/** Borra la cookie de sesión y vuelve al inicio. Location relativa: funciona detrás de cualquier host. */
function salir() {
  const r = new NextResponse(null, { status: 303, headers: { Location: "/" } });
  r.cookies.delete(COOKIE_SESION);
  return r;
}

export const GET = salir;
export const POST = salir;
