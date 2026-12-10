import "server-only";

import ejemplos from "./ejemplos-f4.json";
import type { RespuestaAgente } from "./tipos";

/**
 * Plan B de F6 (agente): respuestas guardadas de las preguntas de ejemplo, generadas por F4 desde las
 * herramientas. Es una copia de evaluacion/cache_ejemplos.json (el build de Docker de la web no ve fuera de
 * services/web); `test_copia_cache_web_igual` en la API falla si se desfasan: al regenerar la caché, copiar
 * el archivo aquí. Solo valen para la empresa demo exacta: con otra planilla las cifras serían de otra empresa.
 */
type Ejemplo = (typeof ejemplos)[number];

export const PREGUNTAS_EJEMPLO: string[] = ejemplos.map((e) => e.pregunta);

function normalizar(texto: string): string {
  return texto.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "").replace(/[^\p{L}\p{N}\s]/gu, " ")
    .replace(/\s+/g, " ").trim();
}

/** La demo de F8 se llama "Ficticia Trébol (demo)"; F4 la guardó como "Ficticia Trébol". */
function esLaEmpresa(e: Ejemplo, empresa: { nombre: string; n_trabajadores: number; publica: boolean }) {
  return empresa.publica && empresa.n_trabajadores === e.condicion.n_trabajadores &&
    empresa.nombre.startsWith(e.condicion.nombre_empresa);
}

export function respuestaGuardada(
  mensaje: string,
  empresa: { nombre: string; n_trabajadores: number; publica: boolean },
): RespuestaAgente | null {
  const buscada = normalizar(mensaje);
  const e = ejemplos.find((x) => normalizar(x.pregunta) === buscada && esLaEmpresa(x, empresa));
  if (!e) return null;
  return {
    respuesta: e.respuesta,
    restricciones_interpretadas: e.restricciones_interpretadas,
    cifras: e.cifras,
    verificada: e.verificada,
    modelo: "respuesta guardada (F4)",
    latencia_ms: 0,
    costo_usd: 0,
    herramientas_usadas: e.herramientas_usadas,
    guardada: true,
  };
}
