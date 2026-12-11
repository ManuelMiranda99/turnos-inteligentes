"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";

import { api, API_URL, mensajeError } from "@/lib/api";
import type { components } from "@/lib/api-tipos";
import { borrarSesion, guardarSesion, leerToken } from "@/lib/sesion";

type ErrorFila = components["schemas"]["ErrorFila"];

/** Estado de los formularios de cuenta (useActionState). */
export type EstadoFormulario = {
  error?: string;
  campos?: Partial<Record<"correo" | "contrasena" | "nombre_organizacion", string[]>>;
  valores?: { correo?: string; nombre_organizacion?: string };
};

// Mismos límites que Pydantic (app/esquemas.py: RegistroIn)
const Registro = z.object({
  correo: z.email("Escribe un correo válido"),
  contrasena: z.string().min(10, "Mínimo 10 caracteres").max(72, "Máximo 72 caracteres"),
  nombre_organizacion: z.string().trim().min(1, "Escribe el nombre de tu organización").max(120),
});

const Entrada = z.object({
  correo: z.email("Escribe un correo válido"),
  contrasena: z.string().min(1, "Escribe tu contraseña"),
});

/** Solo rutas internas: evita redirigir a otro sitio con ?siguiente=//otro.com */
function destinoSeguro(siguiente: FormDataEntryValue | null): string {
  const s = typeof siguiente === "string" ? siguiente : "";
  return s.startsWith("/") && !s.startsWith("//") ? s : "/empresas";
}

export async function registrar(_: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const valores = { correo: String(datos.get("correo") ?? ""), nombre_organizacion: String(datos.get("nombre_organizacion") ?? "") };
  const r = Registro.safeParse(Object.fromEntries(datos));
  if (!r.success) return { campos: z.flattenError(r.error).fieldErrors, valores };

  const cliente = await api();
  const { data, error, response } = await cliente.POST("/auth/registro", { body: r.data });
  if (!data) {
    return {
      error: response.status === 409 ? "Ya existe una cuenta con ese correo. ¿Quieres entrar?" : mensajeError(error),
      valores,
    };
  }
  await guardarSesion(data.access_token);
  redirect("/empresas");
}

export async function entrar(_: EstadoFormulario, datos: FormData): Promise<EstadoFormulario> {
  const valores = { correo: String(datos.get("correo") ?? "") };
  const r = Entrada.safeParse(Object.fromEntries(datos));
  if (!r.success) return { campos: z.flattenError(r.error).fieldErrors, valores };

  const cliente = await api();
  const { data, response } = await cliente.POST("/auth/token", {
    body: { username: r.data.correo, password: r.data.contrasena, scope: "" },
    bodySerializer: (b) => new URLSearchParams(b as Record<string, string>),
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  if (!data) {
    return {
      error: response.status === 401 ? "Correo o contraseña incorrectos." : "No se pudo iniciar sesión. Intenta de nuevo.",
      valores,
    };
  }
  await guardarSesion(data.access_token);
  redirect(destinoSeguro(datos.get("siguiente")));
}

export async function borrarEmpresa(empresaId: number): Promise<{ error?: string }> {
  const cliente = await api();
  const { error, response } = await cliente.DELETE("/empresas/{empresa_id}", {
    params: { path: { empresa_id: empresaId } },
  });
  if (!response.ok) return { error: mensajeError(error, "No se pudo borrar la empresa.") };
  refresh();
  return {};
}

/** Borra la cuenta y todo lo suyo (empresas y planillas, D-19) y cierra la sesión. */
export async function borrarCuenta(): Promise<{ error?: string }> {
  const cliente = await api();
  const { error, response } = await cliente.DELETE("/auth/yo");
  if (!response.ok) return { error: mensajeError(error, "No se pudo borrar la cuenta.") };
  await borrarSesion();
  redirect("/");
}

// --- Asistente de alta (/empresas/nueva) ---

export type PuntoTrabajador = { lat: number; lon: number; aproximada: boolean };
export type ResultadoPlanilla =
  | { ok: true; importados: number; puntos: PuntoTrabajador[] }
  | { ok: false; error?: string; errores?: ErrorFila[] };

const Sede = z.object({
  nombre: z.string().trim().min(1, "Escribe el nombre de la sede").max(120),
  lat: z.number().min(13.5).max(15),
  lon: z.number().min(-91.5).max(-89.5),
});

export async function crearEmpresa(sede: { nombre: string; lat: number; lon: number }):
  Promise<{ id?: number; error?: string }> {
  const r = Sede.safeParse(sede);
  if (!r.success) return { error: r.error.issues.map((i) => i.message).join(". ") };
  const cliente = await api();
  const { data, error } = await cliente.POST("/empresas", { body: r.data });
  if (!data) return { error: mensajeError(error, "No se pudo crear la empresa.") };
  return { id: data.id };
}

async function puntos(empresaId: number): Promise<PuntoTrabajador[]> {
  const cliente = await api();
  const { data } = await cliente.GET("/empresas/{empresa_id}/trabajadores", {
    params: { path: { empresa_id: empresaId } },
  });
  return (data ?? []).map((t) => ({ lat: t.lat, lon: t.lon, aproximada: t.ubicacion_aproximada ?? false }));
}

/** Reenvía el CSV a FastAPI (el navegador nunca habla con la API). Si hay errores, la API no importa nada. */
export async function subirPlanilla(empresaId: number, datos: FormData): Promise<ResultadoPlanilla> {
  const archivo = datos.get("archivo");
  if (!(archivo instanceof File) || archivo.size === 0) return { ok: false, error: "Elige un archivo CSV." };
  const token = await leerToken();
  const cuerpo = new FormData();
  cuerpo.append("archivo", archivo, archivo.name);
  const r = await fetch(`${API_URL}/empresas/${empresaId}/trabajadores/csv`, {
    method: "POST",
    body: cuerpo,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
  const json = await r.json().catch(() => ({}));
  if (r.ok) return { ok: true, importados: json.importados, puntos: await puntos(empresaId) };
  if (r.status === 422 && Array.isArray(json.errores)) return { ok: false, errores: json.errores };
  return { ok: false, error: mensajeError(json, "No se pudo cargar la planilla.") };
}

export async function usarDatosPrueba(empresaId: number, n: number, semilla: number): Promise<ResultadoPlanilla> {
  const cliente = await api();
  const { data, error } = await cliente.POST("/empresas/{empresa_id}/datos-prueba", {
    params: { path: { empresa_id: empresaId }, query: { n, semilla } },
  });
  if (!data) return { ok: false, error: mensajeError(error, "No se pudieron generar los datos de prueba.") };
  return { ok: true, importados: data.n_trabajadores, puntos: await puntos(empresaId) };
}
