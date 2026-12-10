import "server-only";

import { cacheLife } from "next/cache";

import { api, apiPublica } from "@/lib/api";
import type { components } from "@/lib/api-tipos";

/**
 * Caché de las respuestas de la **empresa demo pública** (nunca de empresas privadas).
 *
 * El diagnóstico tarda ~5 s y una comparación ~20 s en la API; la demo no cambia (es de solo lectura), así
 * que su resultado se guarda en la memoria del servidor de Next. La clave incluye la `version` del pronóstico
 * que publica `/salud`: cuando la API carga un modelo nuevo (F5), la clave cambia y se recalcula. Dentro de
 * las funciones cacheadas se usa `apiPublica()` (sin token): ni siquiera por error entra una empresa privada.
 * Una respuesta con error no se guarda: la función lanza y quien llama repite sin caché para dar el mensaje.
 */

type Diagnostico = components["schemas"]["Diagnostico"];
type Comparacion = components["schemas"]["Comparacion"];
type Empresa = { id: number; publica: boolean; creado_en?: string | null };
export type PeticionComparacion =
  | { tipo: "escenario"; nombre: string }
  | { tipo: "optimizar"; cuerpo: components["schemas"]["OptimizarIn"] };

/** Resultado con la misma forma que openapi-fetch ({data, error, response}) para que quien llama no cambie. */
type Resultado<T> = { data?: T; error?: unknown; response: Response };
const desdeCache = <T,>(data: T): Resultado<T> => ({ data, response: new Response(null, { status: 200 }) });

// Una semana como máximo; la invalidación real la hace la versión del pronóstico en la clave
const PERFIL = { stale: 300, revalidate: 86_400, expire: 604_800 };

/** Versión del modelo de pronóstico cargado en la API (cambia cuando F5 publica uno nuevo). */
async function versionPronostico(): Promise<string> {
  try {
    const { data } = await apiPublica().GET("/salud");
    return String((data as { version?: string | null } | undefined)?.version ?? "sin-version");
  } catch {
    return "sin-version";
  }
}

/** Parte de la clave de caché: versión del pronóstico + cuándo se creó la demo (si la API la recrea, cambia). */
async function claveDemo(e: Empresa): Promise<string> {
  return `${await versionPronostico()}|${e.creado_en ?? ""}`;
}

async function diagnosticoDemo(empresaId: number, clave: string): Promise<Diagnostico> {
  "use cache";
  cacheLife(PERFIL);
  void clave; // solo forma parte de la clave de caché
  const { data } = await apiPublica().GET("/empresas/{empresa_id}/diagnostico", { params: { path: { empresa_id: empresaId } } });
  if (!data) throw new Error("diagnóstico no disponible");
  return data;
}

async function comparacionDemo(empresaId: number, clave: string, p: PeticionComparacion): Promise<Comparacion> {
  "use cache";
  cacheLife(PERFIL);
  void clave;
  const cliente = apiPublica();
  const { data } = p.tipo === "escenario"
    ? await cliente.POST("/empresas/{empresa_id}/escenarios/{nombre}", { params: { path: { empresa_id: empresaId, nombre: p.nombre } } })
    : await cliente.POST("/empresas/{empresa_id}/optimizar", { params: { path: { empresa_id: empresaId } }, body: p.cuerpo });
  if (!data) throw new Error("comparación no disponible");
  return data;
}

/** Geometría de los corredores: no depende de ninguna empresa ni del pronóstico. */
export async function corredores(): Promise<unknown> {
  "use cache";
  cacheLife("days");
  const { data } = await apiPublica().GET("/corredores");
  if (!data) throw new Error("corredores no disponibles");
  return data;
}

export async function diagnostico(empresa: Empresa): Promise<Resultado<Diagnostico>> {
  if (empresa.publica) {
    try {
      return desdeCache(await diagnosticoDemo(empresa.id, await claveDemo(empresa)));
    } catch {
      // sigue sin caché: así llega el código y el mensaje de error de la API
    }
  }
  return (await api()).GET("/empresas/{empresa_id}/diagnostico", { params: { path: { empresa_id: empresa.id } } });
}

export async function comparar(empresa: Empresa, p: PeticionComparacion): Promise<Resultado<Comparacion>> {
  if (empresa.publica) {
    try {
      return desdeCache(await comparacionDemo(empresa.id, await claveDemo(empresa), p));
    } catch {
      // sigue sin caché
    }
  }
  const cliente = await api();
  return p.tipo === "escenario"
    ? cliente.POST("/empresas/{empresa_id}/escenarios/{nombre}", { params: { path: { empresa_id: empresa.id, nombre: p.nombre } } })
    : cliente.POST("/empresas/{empresa_id}/optimizar", { params: { path: { empresa_id: empresa.id } }, body: p.cuerpo });
}
