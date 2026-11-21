/**
 * Lecturas de las páginas de universidades (SCRUM-119). Todas toleran fallos: si el backend (Render) está
 * dormido o Supabase no está configurado devuelven `null` / `[]` y la página muestra el hueco con un aviso.
 */
import { apiBaseUrl } from "@/lib/api";
import { getSupabase } from "@/lib/supabase";
import type { OpportunitiesResponse, Opportunity, UniversityStats, UniversitySummary } from "@/types/domain";
import type { GroupSpecimen } from "./types";

const TIMEOUT_MS = 25_000;
const REVALIDATE_S = 600;

async function getJson<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${apiBaseUrl()}${path}`, {
      next: { revalidate: REVALIDATE_S },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

/** `null` = la API no respondió (distinto de lista vacía). */
export function fetchUniversities(): Promise<UniversitySummary[] | null> {
  return getJson<UniversitySummary[]>("/universities");
}

export function fetchUniversityStats(code: string): Promise<UniversityStats | null> {
  return getJson<UniversityStats>(`/universities/${encodeURIComponent(code)}/stats`);
}

export async function fetchOpportunities(code: string, limit = 6): Promise<Opportunity[]> {
  const qs = new URLSearchParams({ university: code, limit: String(limit) });
  const data = await getJson<OpportunitiesResponse>(`/opportunities?${qs}`);
  return data?.items ?? [];
}

/**
 * Grupos activos de una universidad con sus recuentos (líneas, investigadores), ordenados por actividad.
 * Una sola consulta a Supabase con agregados embebidos de PostgREST.
 */
export async function fetchGroupSpecimens(code: string, limit = 8): Promise<GroupSpecimen[]> {
  try {
    const { data, error } = await getSupabase()
      .from("research_group")
      .select("id, name, acronym, area, group_type, official_url, retrieved_at, university!inner(code), research_line(count), group_researcher(count)")
      .eq("active", true)
      .eq("university.code", code.toUpperCase());
    if (error || !data) return [];
    const rows = data as unknown as RawGroupRow[];
    return rows
      .map((g) => ({
        id: g.id,
        name: g.name,
        acronym: g.acronym,
        area: g.area,
        groupType: g.group_type,
        officialUrl: g.official_url,
        retrievedAt: g.retrieved_at,
        lines: g.research_line?.[0]?.count ?? 0,
        researchers: g.group_researcher?.[0]?.count ?? 0,
      }))
      .sort((a, b) => b.lines + b.researchers - (a.lines + a.researchers) || a.name.localeCompare(b.name, "es"))
      .slice(0, limit);
  } catch {
    return [];
  }
}

type RawGroupRow = {
  id: number;
  name: string;
  acronym: string | null;
  area: string | null;
  group_type: string;
  official_url: string;
  retrieved_at: string;
  research_line: { count: number }[] | null;
  group_researcher: { count: number }[] | null;
};
