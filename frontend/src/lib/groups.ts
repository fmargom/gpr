/**
 * Detalle de grupo (SCRUM-65): UNA consulta a Supabase que embebe la universidad, las líneas y los
 * investigadores (a través de la tabla N:M group_researcher). Se listan columnas explícitas porque
 * embedding y search_tsv no son legibles por el rol anon (db/rls.sql).
 */
import type { GroupProjectItem, GroupPublicationItem, GroupSpecimenSummary, MemberRole } from "@/types/domain";
import { apiBaseUrl } from "./api";
import { getSupabase } from "./supabase";

export const GROUP_DETAIL_SELECT = `
  id, name, acronym, group_type, description, area, parent_unit, website, language,
  official_url, source_url, retrieved_at, active,
  university ( code, name, short_name, city, website ),
  research_line ( id, name, description, category, language ),
  group_researcher ( role, researcher ( id, full_name, position, orcid, profile_url ) )
` as const;

export async function getGroupDetail(id: number) {
  const { data, error } = await getSupabase()
    .from("research_group")
    .select(GROUP_DETAIL_SELECT)
    .eq("id", id)
    .order("name", { referencedTable: "research_line" })
    .maybeSingle();
  if (error) throw new Error(`Error al leer el grupo: ${error.message}`);
  return data;
}

export type GroupDetail = NonNullable<Awaited<ReturnType<typeof getGroupDetail>>>;

const ROLE_ORDER: Record<string, number> = { director: 0, member: 1, collaborator: 2, unknown: 3 };

export function roleOf(role: string): MemberRole {
  return role in ROLE_ORDER ? (role as MemberRole) : "unknown";
}

/** Investigadores ordenados: dirección primero y luego por nombre. */
export function sortedMembers(group: GroupDetail) {
  return group.group_researcher
    .filter((m) => m.researcher !== null)
    .sort(
      (a, b) =>
        (ROLE_ORDER[a.role] ?? 3) - (ROLE_ORDER[b.role] ?? 3) ||
        a.researcher!.full_name.localeCompare(b.researcher!.full_name, "es"),
    );
}

/** ODS más frecuente y lista de ODS distintos a partir de las líneas (`research_line.sdg`). */
export function sdgOf(lines: { sdg?: number[] | null }[]): { sdg: number | null; sdgs: number[] } {
  const counts = new Map<number, number>();
  for (const l of lines) for (const s of l.sdg ?? []) counts.set(s, (counts.get(s) ?? 0) + 1);
  const sdgs = [...counts.keys()].sort((a, b) => a - b);
  let sdg: number | null = null;
  for (const [s, n] of counts) if (sdg === null || n > counts.get(sdg)! || (n === counts.get(sdg) && s < sdg)) sdg = s;
  return { sdg, sdgs };
}

/**
 * SCRUM-117: resumen para los especímenes del explorador (una consulta para toda la página de resultados).
 * Si Supabase no está configurado o falla, devuelve un mapa vacío: el explorador dibuja con lo que sabe.
 */
export async function getSpecimenSummaries(ids: number[]): Promise<Map<number, GroupSpecimenSummary>> {
  const out = new Map<number, GroupSpecimenSummary>();
  if (ids.length === 0) return out;
  try {
    const { data, error } = await getSupabase()
      .from("research_group")
      .select("id, area, active, research_line ( sdg ), group_researcher ( count ), group_publication ( count )")
      .in("id", ids);
    if (error || !data) return out;
    // `research_line.sdg` aún no está en types/supabase.ts (regenerar tipos): se tipa a mano.
    type Row = {
      id: number;
      area: string | null;
      active: boolean;
      research_line: { sdg: number[] | null }[];
      group_researcher: unknown;
      group_publication: unknown;
    };
    for (const g of data as unknown as Row[]) {
      const count = (rel: unknown) => (Array.isArray(rel) ? Number((rel[0] as { count?: number })?.count ?? 0) : 0);
      out.set(g.id, {
        id: g.id,
        area: g.area,
        active: g.active,
        lines: g.research_line.length,
        researchers: count(g.group_researcher),
        publications: count(g.group_publication),
        ...sdgOf(g.research_line),
      });
    }
  } catch {
    // Sin Supabase: especímenes con datos mínimos.
  }
  return out;
}

/** Publicaciones recientes del grupo (OpenAlex). Vacío si aún no están cargadas o si falla la consulta. */
export async function getGroupPublications(id: number, limit = 6): Promise<{ items: GroupPublicationItem[]; total: number }> {
  try {
    const { data, error, count } = await getSupabase()
      .from("group_publication")
      .select("publication ( id, title, year, venue, doi, url, cited_by_count )", { count: "exact" })
      .eq("group_id", id)
      .order("year", { referencedTable: "publication", ascending: false, nullsFirst: false })
      .limit(60);
    if (error || !data) return { items: [], total: 0 };
    const items = data
      .map((r) => r.publication as GroupPublicationItem | null)
      .filter((p): p is GroupPublicationItem => p !== null)
      .sort((a, b) => (b.year ?? 0) - (a.year ?? 0) || b.cited_by_count - a.cited_by_count)
      .slice(0, limit);
    return { items, total: count ?? items.length };
  } catch {
    return { items: [], total: 0 };
  }
}

/** Proyectos relacionados (CORDIS). Vacío si aún no están cargados o si falla la consulta. */
export async function getGroupProjects(id: number, limit = 8): Promise<GroupProjectItem[]> {
  try {
    const { data, error } = await getSupabase()
      .from("group_project")
      .select("role, project ( id, title, acronym, programme, start_date, end_date, url, source )")
      .eq("group_id", id)
      .limit(40);
    if (error || !data) return [];
    return data
      .filter((r) => r.project !== null)
      .map((r) => ({ ...(r.project as Omit<GroupProjectItem, "role">), role: r.role }))
      .sort((a, b) => (b.start_date ?? "").localeCompare(a.start_date ?? ""))
      .slice(0, limit);
  } catch {
    return [];
  }
}

/** ODS por línea de investigación del grupo (columna `research_line.sdg`, SCRUM-98). */
export async function getLineSdgs(groupId: number): Promise<Map<number, number[]>> {
  const out = new Map<number, number[]>();
  try {
    const { data, error } = await getSupabase().from("research_line").select("id, sdg").eq("group_id", groupId);
    if (error || !data) return out;
    for (const l of data as unknown as { id: number; sdg: number[] | null }[]) out.set(l.id, l.sdg ?? []);
  } catch {
    // Sin ODS: la ficha simplemente no los muestra.
  }
  return out;
}

/** Respuesta de GET /groups/{id} (backend/app/groups.py, SCRUM-127). */
type ApiGroupDetail = {
  id: number;
  name: string;
  acronym: string | null;
  group_type: string;
  description: string | null;
  area: string | null;
  parent_unit: string | null;
  website: string | null;
  language: string | null;
  official_url: string;
  source_url: string;
  retrieved_at: string;
  active: boolean;
  university: { code: string; name: string; short_name: string | null; city: string; website: string | null };
  lines: {
    id: number;
    name: string;
    description: string | null;
    category: string | null;
    language: string | null;
    sdg: number[];
  }[];
  researchers: {
    id: number;
    full_name: string;
    role: string;
    position: string | null;
    orcid: string | null;
    profile_url: string | null;
  }[];
  publications: GroupPublicationItem[];
  n_publications: number;
  projects: GroupProjectItem[];
  projects_note: string | null;
};

export type GroupBundle = {
  group: GroupDetail;
  publications: { items: GroupPublicationItem[]; total: number };
  projects: GroupProjectItem[];
  lineSdgs: Map<number, number[]>;
  /** Aviso de precisión de CORDIS que da la API (null si los datos vienen de Supabase). */
  projectsNote: string | null;
};

/**
 * Ficha completa desde la API (GET /groups/{id}, SCRUM-127). `undefined` si la API no responde o falla (el
 * llamador recurre a Supabase); `null` si el grupo no existe.
 */
export async function getGroupFromApi(id: number, timeoutMs = 8000): Promise<GroupBundle | null | undefined> {
  try {
    const res = await fetch(`${apiBaseUrl()}/groups/${id}`, { cache: "no-store", signal: AbortSignal.timeout(timeoutMs) });
    if (res.status === 404) return null;
    if (!res.ok) return undefined;
    const g = (await res.json()) as ApiGroupDetail;
    // Misma forma que la lectura de Supabase (GROUP_DETAIL_SELECT), para no tocar la ficha.
    const group = {
      id: g.id,
      name: g.name,
      acronym: g.acronym,
      group_type: g.group_type,
      description: g.description,
      area: g.area,
      parent_unit: g.parent_unit,
      website: g.website,
      language: g.language,
      official_url: g.official_url,
      source_url: g.source_url,
      retrieved_at: g.retrieved_at,
      active: g.active,
      university: g.university,
      research_line: g.lines.map((l) => ({
        id: l.id,
        name: l.name,
        description: l.description,
        category: l.category,
        language: l.language,
      })),
      group_researcher: g.researchers.map((r) => ({
        role: r.role,
        researcher: { id: r.id, full_name: r.full_name, position: r.position, orcid: r.orcid, profile_url: r.profile_url },
      })),
    } as unknown as GroupDetail;
    return {
      group,
      publications: { items: g.publications.slice(0, 6), total: g.n_publications },
      projects: g.projects.slice(0, 8),
      lineSdgs: new Map(g.lines.map((l) => [l.id, l.sdg ?? []])),
      projectsNote: g.projects_note,
    };
  } catch {
    return undefined;
  }
}

/** Ficha completa: primero la API; si falla, la lectura directa de Supabase. `null` si el grupo no existe. */
export async function getGroupBundle(id: number): Promise<GroupBundle | null> {
  const fromApi = await getGroupFromApi(id);
  if (fromApi !== undefined) return fromApi;
  const group = await getGroupDetail(id);
  if (!group) return null;
  const [publications, projects, lineSdgs] = await Promise.all([
    getGroupPublications(id),
    getGroupProjects(id),
    getLineSdgs(id),
  ]);
  return { group, publications, projects, lineSdgs, projectsNote: null };
}
