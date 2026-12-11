import { z } from "zod";

const Fila = z.object({
  codigo: z.string(),
  zona: z.string(),
  area: z.string(),
  hora_actual: z.string(),
  hora_nueva: z.string(),
  teletrabajo_actual: z.number(),
  teletrabajo_nuevo: z.number(),
  ahorro_horas_mes: z.number().nullable(),
});

const COLUMNAS = ["codigo", "zona", "area", "hora_actual", "hora_nueva", "dias_teletrabajo_actual",
  "dias_teletrabajo_nuevo", "cambia", "horas_ahorradas_mes"];

/** Celda CSV: comillas si hace falta y sin fórmulas (Excel ejecuta celdas que empiezan con = + - @). */
function celda(v: string | number | null): string {
  let s = v == null ? "" : String(v);
  if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\n;]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

/**
 * Arma el CSV de la propuesta con las filas que ya calculó la página (no vuelve a optimizar: tardaría ~20 s).
 * No llama a la API ni lee datos de otra empresa: solo da formato a lo que el navegador ya tiene.
 */
export async function POST(request: Request, ctx: RouteContext<"/empresas/[id]/optimizar/propuesta.csv">) {
  const { id } = await ctx.params;
  let json: unknown;
  try {
    const datos = await request.formData();         // falla si no es un formulario: 400, no 500
    json = JSON.parse(String(datos.get("filas") ?? "[]"));
  } catch {
    json = null;
  }
  const r = z.array(Fila).max(5000).safeParse(json);
  if (!r.success) return new Response("La propuesta no tiene el formato esperado.", { status: 400 });
  const lineas = [
    COLUMNAS.join(","),
    ...r.data.map((f) => [
      f.codigo, f.zona, f.area, f.hora_actual, f.hora_nueva, f.teletrabajo_actual, f.teletrabajo_nuevo,
      f.hora_nueva !== f.hora_actual || f.teletrabajo_nuevo !== f.teletrabajo_actual ? "si" : "no",
      f.ahorro_horas_mes,
    ].map(celda).join(",")),
  ];
  // BOM: Excel en español abre bien las tildes
  return new Response("﻿" + lineas.join("\r\n") + "\r\n", {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="propuesta_horarios_empresa_${Number(id) || "x"}.csv"`,
    },
  });
}
