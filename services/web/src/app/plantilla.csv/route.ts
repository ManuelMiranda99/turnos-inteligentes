import { API_URL } from "@/lib/api";

/** Plantilla de la planilla (la genera FastAPI). Mismo origen que la web: el navegador no ve la API. */
export async function GET() {
  const r = await fetch(`${API_URL}/plantilla.csv`, { cache: "no-store" });
  return new Response(await r.text(), {
    status: r.status,
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": 'attachment; filename="plantilla_trabajadores.csv"',
    },
  });
}
