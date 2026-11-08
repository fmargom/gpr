/**
 * Cliente tipado del backend FastAPI (búsqueda). URL por entorno: NEXT_PUBLIC_API_URL.
 * Los tipos reflejan backend/app/search.py (SearchResponse).
 */
import type { GroupType } from "@/types/domain";
import type { UniversityCode } from "./labels";

export type MatchedField = "group.name" | "group.description" | "group.area" | "line.name" | "line.description";

export interface MatchedLine {
  line_id: number;
  name: string;
  score: number;
}

export interface SearchResult {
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
  mode: "lexical";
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

export function buildSearchQuery(p: SearchParams): URLSearchParams {
  const qs = new URLSearchParams({ q: p.q });
  p.university?.forEach((u) => qs.append("university", u));
  p.city?.forEach((c) => qs.append("city", c));
  p.groupType?.forEach((t) => qs.append("group_type", t));
  if (p.limit) qs.set("limit", String(p.limit));
  if (p.offset) qs.set("offset", String(p.offset));
  return qs;
}

export async function searchGroups(p: SearchParams, signal?: AbortSignal): Promise<SearchResponse> {
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}/search?${buildSearchQuery(p)}`, { signal, cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError || (err instanceof DOMException && err.name === "AbortError")) throw err;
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
