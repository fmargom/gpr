import { ApiError, apiBaseUrl, withTimeout } from "@/lib/api";
import type { CompareKind, CompareResponse, UniversitySummary } from "@/types/domain";

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}${path}`, { signal: withTimeout(signal), cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError || signal?.aborted) throw err;
    throw new ApiError("No se ha podido contactar con el servidor");
  }
  if (!res.ok) {
    const msg =
      res.status === 404
        ? "Alguno de los elementos no existe en el catálogo"
        : res.status === 422
          ? "Elige entre 2 y 4 elementos del mismo tipo"
          : res.status === 503
            ? "La base de datos no está disponible en este momento"
            : `Error del servidor (${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return (await res.json()) as T;
}

export function fetchCompare(ids: string[], signal?: AbortSignal) {
  return getJson<CompareResponse>(`/compare?ids=${ids.map(encodeURIComponent).join(",")}`, signal);
}

export function fetchUniversities(signal?: AbortSignal) {
  return getJson<UniversitySummary[]>("/universities", signal);
}

export const KIND_LABEL: Record<CompareKind, { one: string; many: string }> = {
  group: { one: "grupo", many: "grupos" },
  university: { one: "universidad", many: "universidades" },
};

/** Estilo de cada capa: tinta + acentos de gráfico (DESIGN §9) y trazo distinto para no depender del color. */
export const LAYERS = [
  { color: "var(--ink)", dash: undefined, mark: "I" },
  { color: "var(--chlorophyll)", dash: "6 3", mark: "II" },
  { color: "var(--ochre)", dash: "2 3", mark: "III" },
  { color: "var(--oxide)", dash: "8 3 2 3", mark: "IV" },
] as const;

export const KPI_LABEL: Record<string, string> = {
  groups: "Grupos",
  lines: "Líneas",
  researchers: "Investigadores",
  publications: "Publicaciones",
  projects: "Proyectos",
};

export const SDG_NAME: Record<number, string> = {
  1: "Fin de la pobreza", 2: "Hambre cero", 3: "Salud y bienestar", 4: "Educación de calidad",
  5: "Igualdad de género", 6: "Agua limpia", 7: "Energía asequible", 8: "Trabajo decente",
  9: "Industria e innovación", 10: "Menos desigualdades", 11: "Ciudades sostenibles",
  12: "Producción responsable", 13: "Acción por el clima", 14: "Vida submarina",
  15: "Ecosistemas terrestres", 16: "Paz y justicia", 17: "Alianzas",
};
