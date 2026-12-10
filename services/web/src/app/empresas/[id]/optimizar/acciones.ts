"use server";

import { z } from "zod";

import { api, mensajeApi } from "@/lib/api";
import { comparar } from "@/lib/cache-demo";
import type { components } from "@/lib/api-tipos";

export type Comparacion = components["schemas"]["Comparacion"];

export type EstadoPolitica = {
  comparacion?: Comparacion;
  error?: string;
  campos?: Record<string, string[] | undefined>;
};

const HHMM = /^([01]\d|2[0-3]):[0-5]\d$/;

// Mismos límites que Pydantic (app/esquemas.py: OptimizarIn y RestriccionCobertura)
const Propia = z.object({
  paso_min: z.coerce.number().pipe(z.union([z.literal(15), z.literal(30), z.literal(60)])),
  usar_teletrabajo: z.boolean(),
  cambio_max_min: z.coerce.number().int().min(0).max(600).nullable(),
  hora_minimo: z.string().regex(HHMM, "Escribe la hora como HH:MM, p. ej. 09:00"),
  minimos: z.array(z.object({
    area: z.string().min(1),
    minimo: z.coerce.number().min(0, "Entre 0 y 100 %").max(100, "Entre 0 y 100 %"),
  })),
  areas_fijas: z.array(z.string().min(1)),
});

/** Lee el formulario: modo "predefinido" (escenario de F3) o "propia" (política de la empresa). */
function leer(datos: FormData) {
  const areas = datos.getAll("area").map(String);
  return {
    modo: String(datos.get("modo") ?? "predefinido"),
    escenario: String(datos.get("escenario") ?? ""),
    propia: {
      paso_min: datos.get("paso_min") ?? "30",
      usar_teletrabajo: datos.get("usar_teletrabajo") === "on",
      cambio_max_min: datos.get("cambio_max_min") ? datos.get("cambio_max_min") : null,
      hora_minimo: String(datos.get("hora_minimo") ?? "09:00"),
      // Un mínimo vacío = sin restricción para esa área
      minimos: areas
        .map((area) => ({ area, minimo: String(datos.get(`minimo:${area}`) ?? "").trim() }))
        .filter((m) => m.minimo !== ""),
      areas_fijas: areas.filter((a) => datos.get(`fija:${a}`) === "on"),
    },
  };
}

export async function compararPolitica(empresaId: number, _: EstadoPolitica, datos: FormData): Promise<EstadoPolitica> {
  const f = leer(datos);
  // Sin acceso, 404 (D-19). `publica` decide si la respuesta puede salir de la caché de la demo
  const { data: empresa } = await (await api()).GET("/empresas/{empresa_id}", { params: { path: { empresa_id: empresaId } } });
  if (!empresa) return { error: "Empresa no encontrada." };

  if (f.modo === "predefinido") {
    if (!f.escenario) return { error: "Elige un escenario." };
    const { data, error, response } = await comparar(empresa, { tipo: "escenario", nombre: f.escenario });
    return data ? { comparacion: data } : { error: mensajeApi(response, error, "No se pudo evaluar el escenario.") };
  }

  const r = Propia.safeParse(f.propia);
  if (!r.success) {
    const campos: Record<string, string[]> = {};
    for (const i of r.error.issues) {
      const clave = i.path[0] === "minimos" ? "minimos" : String(i.path[0]);
      (campos[clave] ??= []).push(i.message);
    }
    return { error: "Revisa los campos marcados.", campos };
  }
  const p = r.data;
  const { data, error, response } = await comparar(empresa, {
    tipo: "optimizar",
    cuerpo: {
      paso_min: p.paso_min,
      usar_teletrabajo: p.usar_teletrabajo,
      ahorro_minimo_min: 30, // D-23
      cambio_max_min: p.cambio_max_min,
      restricciones: p.minimos.map((m) => ({ area: m.area, hora: p.hora_minimo, minimo: m.minimo / 100 })),
      areas_fijas: p.areas_fijas,
    },
  });
  return data ? { comparacion: data } : { error: mensajeApi(response, error, "No se pudo optimizar el horario.") };
}
