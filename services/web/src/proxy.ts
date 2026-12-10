import { NextResponse, type NextRequest } from "next/server";

/** Rutas privadas: sin cookie de sesión, a /entrar. La página de cada empresa no está aquí: la demo pública
 *  se ve sin sesión y la API responde 404 a quien no tiene acceso a una empresa privada (D-19). */
export function proxy(request: NextRequest) {
  if (!request.cookies.has("sesion")) {
    const destino = request.nextUrl.clone();          // URL absoluta (Next no acepta relativas en el proxy)
    destino.pathname = "/entrar";
    destino.search = "";
    destino.searchParams.set("siguiente", request.nextUrl.pathname);
    return NextResponse.redirect(destino);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/empresas", "/empresas/nueva"],
};
