/**
 * Cliente tipado del backend FastAPI (búsqueda léxica, semántica e híbrida). URL por entorno: NEXT_PUBLIC_API_URL.
 * Los tipos reflejan backend/app/search.py (SearchResponse).
 */
import type { GroupType } from "@/types/domain";
import type { UniversityCode } from "./labels";

export type MatchedField =
  | "group.name"
  | "group.description"
  | "group.area"
  | "line.name"
  | "line.description"
  | "line.keywords"
  | "semantic";

/** Modo de búsqueda de GET /search (SCRUM-45). El backend degrada a "lexical" si no hay embeddings. */
export type SearchMode = "lexical" | "semantic" | "hybrid";

export interface MatchedLine {
  line_id: number;
  name: string;
  score: number;
  match?: "lexical" | "semantic";
  /** SCRUM-136: palabras clave de la línea que casan con la consulta. */
  keywords?: string[];
}

/** SCRUM-127: datos del grupo que /search añade a cada resultado (ausentes en backends anteriores). */
export interface SearchFacts {
  area?: string | null;
  active?: boolean | null;
  dominant_sdg?: number | null;
  sdgs?: number[];
  n_lines?: number | null;
  n_researchers?: number | null;
  n_publications?: number | null;
  n_projects?: number | null;
  /** SCRUM-136: unidad organizativa del grupo y la unidad de la que depende. */
  unit_id?: number | null;
  unit_name?: string | null;
  parent_unit_name?: string | null;
}

export interface SearchResult extends SearchFacts {
  group_id: number;
  group_name: string;
  acronym: string | null;
  group_type: GroupType;
  university_code: UniversityCode;
  university_name: string;
  city: string;
  official_url: string;
  score: number;
  matched_fields: MatchedField[];
  matched_lines: MatchedLine[];
}

export interface SearchResponse {
  query: string;
  mode: SearchMode;
  total: number;
  limit: number;
  offset: number;
  results: SearchResult[];
}

export interface SearchParams {
  q: string;
  university?: string[];
  city?: string[];
  groupType?: string[];
  /** SCRUM-127: filtros que ahora resuelve el servidor. */
  area?: string[];
  sdg?: number[];
  active?: boolean;
  /** SCRUM-136: unidad organizativa (organizational_unit.id). */
  unitId?: number[];
  mode?: SearchMode;
  limit?: number;
  offset?: number;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function apiBaseUrl(): string {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url) throw new ApiError("Falta configurar NEXT_PUBLIC_API_URL");
  return url.replace(/\/+$/, "");
}

/**
 * Tiempo máximo de espera de una petición al backend. El plan gratuito de Render tarda 30–60 s en despertar,
 * así que el margen es amplio; pasado este tiempo se muestra un error con opción de reintentar.
 */
export const API_TIMEOUT_MS = 90_000;

/** Combina la señal del componente (cancelación) con un timeout. */
export function withTimeout(signal: AbortSignal | undefined, ms = API_TIMEOUT_MS): AbortSignal {
  const timeout = AbortSignal.timeout(ms);
  return signal ? AbortSignal.any([signal, timeout]) : timeout;
}

let warmedUp = false;
/**
 * Despierta el backend en segundo plano (GET /health) para que la primera búsqueda o mensaje no espere al
 * arranque en frío de Render. Se llama una vez por carga de página; los errores se ignoran.
 */
export function warmUpApi(): void {
  if (warmedUp || typeof window === "undefined") return;
  warmedUp = true;
  try {
    fetch(`${apiBaseUrl()}/health`, { cache: "no-store", signal: AbortSignal.timeout(API_TIMEOUT_MS) }).catch(() => {});
  } catch {
    // Sin NEXT_PUBLIC_API_URL: no hay nada que despertar.
  }
}

export function buildSearchQuery(p: SearchParams): URLSearchParams {
  const qs = new URLSearchParams({ q: p.q });
  p.university?.forEach((u) => qs.append("university", u));
  p.city?.forEach((c) => qs.append("city", c));
  p.groupType?.forEach((t) => qs.append("group_type", t));
  p.area?.forEach((a) => qs.append("area", a));
  p.sdg?.forEach((s) => qs.append("sdg", String(s)));
  p.unitId?.forEach((u) => qs.append("unit_id", String(u)));
  if (p.active !== undefined) qs.set("active", String(p.active));
  if (p.mode) qs.set("mode", p.mode);
  if (p.limit) qs.set("limit", String(p.limit));
  if (p.offset) qs.set("offset", String(p.offset));
  return qs;
}

export async function searchGroups(p: SearchParams, signal?: AbortSignal): Promise<SearchResponse> {
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}/search?${buildSearchQuery(p)}`, {
      signal: withTimeout(signal),
      cache: "no-store",
    });
  } catch (err) {
    if (err instanceof ApiError || signal?.aborted) throw err;
    if (err instanceof DOMException && err.name === "TimeoutError")
      throw new ApiError("El servidor de búsqueda está tardando demasiado en responder. Inténtalo de nuevo.");
    throw new ApiError("No se ha podido contactar con el servidor de búsqueda");
  }
  if (!res.ok) {
    const msg =
      res.status === 503
        ? "La base de datos no está disponible en este momento"
        : res.status === 422
          ? "La consulta no es válida (mínimo 2 caracteres)"
          : `Error del servidor de búsqueda (${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return (await res.json()) as SearchResponse;
}
