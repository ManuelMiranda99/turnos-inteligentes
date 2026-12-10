import { NextResponse } from "next/server";

import { apiPublica } from "@/lib/api";

/** Redirige a la empresa demo pública (la crea la API al arrancar) en modo lectura. */
export async function GET() {
  const { data } = await apiPublica().GET("/empresas");
  const demo = data?.find((e) => e.publica);
  return new NextResponse(null, { status: 307, headers: { Location: demo ? `/empresas/${demo.id}` : "/" } });
}
