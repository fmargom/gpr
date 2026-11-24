/**
 * Datos de la portada (SCRUM-115). Todo es "best effort": si la API o Supabase no responden, cada función
 * devuelve null y la portada se pinta igualmente con sus estados vacíos. Se cachea 1 h (ISR).
 */
import type { Opportunity, OpportunitiesResponse, UniversityStats, UniversitySummary } from "@/types/domain";
import { getSupabase } from "./supabase";
import { normalize } from "./text";

const REVALIDATE = 3600;
/** La portada no espera a un backend dormido: pasado este tiempo se muestra sin esos datos. */
const LANDING_TIMEOUT_MS = 8000;

async function getJson<T>(path: string): Promise<T | null> {
  const base = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");
  if (!base) return null;
  try {
    const res = await fetch(`${base}${path}`, {
      next: { revalidate: REVALIDATE },
      signal: AbortSignal.timeout(LANDING_TIMEOUT_MS),
    });
    return res.ok ? ((await res.json()) as T) : null;
  } catch {
    return null;
  }
}

export type UniversityWithStats = UniversitySummary & { stats: UniversityStats | null };

export async function getUniversities(): Promise<UniversityWithStats[] | null> {
  const list = await getJson<UniversitySummary[]>("/universities");
  if (!list?.length) return null;
  const stats = await Promise.all(
    list.map((u) => getJson<UniversityStats>(`/universities/${encodeURIComponent(u.code)}/stats`)),
  );
  return list.map((u, i) => ({ ...u, stats: stats[i] }));
}

/** Cifras de cobertura para la portada del asistente (SCRUM-142). */
export async function getCoverage(): Promise<{ universities: number; groups: number; opportunities: number | null } | null> {
  const [list, opps] = await Promise.all([
    getJson<UniversitySummary[]>("/universities"),
    getJson<OpportunitiesResponse>("/opportunities?status=open&limit=1"),
  ]);
  if (!list?.length) return null;
  return {
    universities: list.length,
    groups: list.reduce((n, u) => n + (u.groups ?? 0), 0),
    opportunities: opps ? opps.total : null,
  };
}

export async function getOpenOpportunities(limit = 4): Promise<Opportunity[] | null> {
  const r = await getJson<OpportunitiesResponse>(`/opportunities?status=open&limit=${limit}`);
  return r ? r.items : null;
}

/** Grupo destacado de la portada: lo justo para dibujar su espécimen y filtrar en vivo. */
export type FieldSpecimen = {
  id: number;
  name: string;
  area: string | null;
  university: string;
  lines: number;
  researchers: number;
  publications: number;
  /** Texto normalizado (nombre, área, líneas) para el filtrado local instantáneo. */
  haystack: string;
};

type Row = {
  id: number;
  name: string;
  area: string | null;
  university: { code: string } | null;
  research_line: { name: string }[];
  group_researcher: { count: number }[];
  group_publication: { count: number }[];
};

/**
 * Especímenes del campo de la portada: grupos activos de cada universidad con más líneas publicadas.
 * Una consulta a Supabase (clave anon, RLS) con recuentos embebidos.
 */
export async function getFieldSpecimens(count = 12): Promise<FieldSpecimen[] | null> {
  try {
    const { data, error } = await getSupabase()
      .from("research_group")
      .select(
        "id, name, area, university ( code ), research_line ( name ), group_researcher ( count ), group_publication ( count )",
      )
      .eq("active", true)
      .filter("duplicate_of", "is", null)
      .eq("group_type", "group")
      .limit(240)
      .abortSignal(AbortSignal.timeout(LANDING_TIMEOUT_MS));
    if (error || !data) return null;
    const rows = (data as unknown as Row[])
      .filter((r) => r.research_line.length > 0)
      .map<FieldSpecimen>((r) => ({
        id: r.id,
        name: r.name,
        area: r.area,
        university: r.university?.code ?? "",
        lines: r.research_line.length,
        researchers: r.group_researcher[0]?.count ?? 0,
        publications: r.group_publication[0]?.count ?? 0,
        haystack: normalize([r.name, r.area ?? "", ...r.research_line.map((l) => l.name)].join(" · ")),
      }))
      .sort((a, b) => b.lines + b.researchers / 4 - (a.lines + a.researchers / 4) || a.id - b.id);
    // Reparto equilibrado entre universidades (round-robin) para que el campo sea representativo.
    const byUni = new Map<string, FieldSpecimen[]>();
    for (const r of rows) byUni.set(r.university, [...(byUni.get(r.university) ?? []), r]);
    const queues = [...byUni.values()];
    const out: FieldSpecimen[] = [];
    while (out.length < count && queues.some((q) => q.length)) {
      for (const q of queues) {
        const next = q.shift();
        if (next && out.length < count) out.push(next);
      }
    }
    return out.length ? out : null;
  } catch {
    return null;
  }
}
