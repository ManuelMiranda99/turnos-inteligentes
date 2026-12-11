import "server-only";

import createClient from "openapi-fetch";

import type { paths } from "@/lib/api-tipos";
import { leerToken } from "@/lib/sesion";

/** URL de FastAPI vista desde el servidor de Next (en el compose: http://api:8000). El navegador nunca la usa. */
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

/** Cliente tipado de la API con el token de la cookie de sesión (si hay). Solo en código de servidor. */
export async function api() {
  const token = await leerToken();
  return createClient<paths>({
    baseUrl: API_URL,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
}

/** Cliente sin sesión, para lo público (empresa demo, plantilla, sedes de prueba). */
export function apiPublica() {
  return createClient<paths>({ baseUrl: API_URL, cache: "no-store" });
}

type ErrorValidacion = { type?: string; loc?: (string | number)[]; msg?: string; ctx?: Record<string, unknown> };

/** Los errores de validación de Pydantic vienen en inglés: al usuario le llegan en español. */
function traducirValidacion(e: ErrorValidacion): string {
  const campo = String(e.loc?.at(-1) ?? "");
  if (campo === "correo") return "Escribe un correo válido (con un dominio real, p. ej. nombre@empresa.com)";
  const ctx = e.ctx ?? {};
  switch (e.type) {
    case "missing": return `Falta el campo «${campo}»`;
    case "string_too_short": return `«${campo}» necesita al menos ${ctx.min_length} caracteres`;
    case "string_too_long": return `«${campo}» admite como máximo ${ctx.max_length} caracteres`;
    case "greater_than": return `«${campo}» debe ser mayor que ${ctx.gt}`;
    case "greater_than_equal": return `«${campo}» debe ser al menos ${ctx.ge}`;
    case "less_than_equal": return `«${campo}» debe ser como máximo ${ctx.le}`;
    case "string_pattern_mismatch": return `«${campo}» debe tener formato HH:MM (p. ej. 08:30)`;
    default: return "Hay un dato inválido; revisa el formulario";
  }
}

/** Mensaje legible de un error de FastAPI ({detail: string | [{msg}]}). */
export function mensajeError(error: unknown, porDefecto = "Algo salió mal. Intenta de nuevo."): string {
  const detalle = (error as { detail?: unknown } | undefined)?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle) && detalle.length > 0) {
    return [...new Set(detalle.map((d) => traducirValidacion(d as ErrorValidacion)))].filter(Boolean).join(". ") || porDefecto;
  }
  return porDefecto;
}

/** Mensaje para el usuario según el código HTTP: nunca trazas ni rutas internas. */
export function mensajeApi(response: Response, error: unknown, porDefecto?: string): string {
  if (response.status === 503) return "El pronóstico de tráfico no está disponible en este momento. Intenta de nuevo en unos minutos.";
  if (response.status >= 500) return "El servidor de análisis tuvo un problema. Intenta de nuevo en un momento.";
  return mensajeError(error, porDefecto);
}
