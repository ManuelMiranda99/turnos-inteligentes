import "server-only";

import { cookies } from "next/headers";

/** Cookie con el JWT de FastAPI. httpOnly: el JavaScript del navegador no la ve (D-07, D-19). */
export const COOKIE_SESION = "sesion";
const OCHO_HORAS = 8 * 60 * 60;

export async function leerToken(): Promise<string | undefined> {
  return (await cookies()).get(COOKIE_SESION)?.value;
}

/** Solo en Server Actions o Route Handlers (HTTP no permite poner cookies durante el render). */
export async function guardarSesion(token: string) {
  (await cookies()).set(COOKIE_SESION, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: OCHO_HORAS,
    // En el compose se entra por http://localhost:3000; activar con COOKIE_SEGURA=1 detrás de HTTPS
    secure: process.env.COOKIE_SEGURA === "1",
  });
}

export async function borrarSesion() {
  (await cookies()).delete(COOKIE_SESION);
}
