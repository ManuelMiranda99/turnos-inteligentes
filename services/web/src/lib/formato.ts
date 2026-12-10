const entero = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 0 });
const unDecimal = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 1 });

/** "1,280 h" (sin decimales desde 100 h; con uno por debajo). */
export function horas(n: number | null | undefined): string {
  if (n == null) return "—";
  return `${Math.abs(n) >= 100 ? entero.format(n) : unDecimal.format(n)} h`;
}

export function quetzales(n: number | null | undefined): string {
  return n == null ? "—" : `Q${entero.format(n)}`;
}

export function minutos(n: number | null | undefined): string {
  return n == null ? "—" : `${unDecimal.format(n)} min`;
}

export function porcentaje(parte: number, total: number): string {
  return total > 0 ? `${entero.format((100 * parte) / total)} %` : "—";
}

/** Rango p25–p75 de una cifra, si la API lo dio. */
export function rango(p25: number | null | undefined, p75: number | null | undefined, f: (n: number) => string): string | null {
  return p25 != null && p75 != null ? `${f(p25)} – ${f(p75)}` : null;
}
