/**
 * Detalle de grupo (SCRUM-65): UNA consulta a Supabase que embebe la universidad, las líneas y los
 * investigadores (a través de la tabla N:M group_researcher). Se listan columnas explícitas porque
 * embedding y search_tsv no son legibles por el rol anon (db/rls.sql).
 */
import type { GroupProjectItem, GroupPublicationItem, GroupSpecimenSummary, MemberRole } from "@/types/domain";
import { apiBaseUrl } from "./api";
import type { SupabaseClient } from "@supabase/supabase-js";
import { getSupabase } from "./supabase";

/**
 * SCRUM-136: cliente sin tipos para las columnas y tablas nuevas (keywords, funder, organizational_unit) que aún no
 * están en types/supabase.ts. Las lecturas que lo usan toleran que la columna no exista (devuelven vacío).
 */
function untyped(): SupabaseClient {
  return getSupabase() as unknown as SupabaseClient;
}

/** Unidad organizativa del grupo y, si se conoce, la unidad de la que depende (SCRUM-136). */
export type GroupUnit = { name: string; type: string; parent: { name: string; type: string } | null };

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
    // SCRUM-136: con `funder`; si la columna aún no existe, se repite sin ella.
    const first = await untyped()
      .from("group_project")
      .select("role, project ( id, title, acronym, programme, funder, start_date, end_date, url, source )")
      .eq("group_id", id)
      .limit(40);
    if (!first.error && first.data) {
      return (first.data as unknown as { role: string; project: Omit<GroupProjectItem, "role"> | null }[])
        .filter((r) => r.project !== null)
        .map((r) => ({ ...r.project!, role: r.role }))
        .sort((a, b) => (b.start_date ?? "").localeCompare(a.start_date ?? ""))
        .slice(0, limit);
    }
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

/** SCRUM-136: keywords de cada línea del grupo. Vacío si la columna aún no existe o si falla la consulta. */
export async function getLineKeywords(groupId: number): Promise<Map<number, string[]>> {
  const out = new Map<number, string[]>();
  try {
    const { data, error } = await untyped().from("research_line").select("id, keywords").eq("group_id", groupId);
    if (error || !data) return out;
    for (const l of data as { id: number; keywords: string[] | null }[]) out.set(l.id, l.keywords ?? []);
  } catch {
    // Sin keywords: la ficha no muestra etiquetas.
  }
  return out;
}

/** SCRUM-136: unidad organizativa del grupo (y su padre). `null` si no tiene o si aún no está cargada. */
export async function getGroupUnit(groupId: number): Promise<GroupUnit | null> {
  try {
    const sb = untyped();
    const g = await sb.from("research_group").select("unit_id").eq("id", groupId).maybeSingle();
    const unitId = (g.data as { unit_id: number | null } | null)?.unit_id;
    if (g.error || !unitId) return null;
    type Row = { id: number; name: string; type: string; parent_unit_id: number | null };
    const u = await sb.from("organizational_unit").select("id, name, type, parent_unit_id").eq("id", unitId).maybeSingle();
    const unit = u.data as Row | null;
    if (u.error || !unit) return null;
    let parent: GroupUnit["parent"] = null;
    if (unit.parent_unit_id) {
      const p = await sb.from("organizational_unit").select("id, name, type").eq("id", unit.parent_unit_id).maybeSingle();
      const row = p.data as Row | null;
      if (!p.error && row) parent = { name: row.name, type: row.type };
    }
    return { name: unit.name, type: unit.type, parent };
  } catch {
    return null;
  }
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
  /** SCRUM-136 (ausente en backends anteriores). */
  unit?: {
    id: number;
    name: string;
    type: string;
    parent_unit_id: number | null;
    parent?: { id: number; name: string; type: string } | null;
  } | null;
  university: { code: string; name: string; short_name: string | null; city: string; website: string | null };
  lines: {
    id: number;
    name: string;
    description: string | null;
    category: string | null;
    language: string | null;
    sdg: number[];
    keywords?: string[];
  }[];
  researchers: {
    id: number;
    full_name: string;
    role: string;
    position: string | null;
    orcid: string | null;
    profile_url: string | null;
    n_publications?: number;
  }[];
  publications: (GroupPublicationItem & { topics?: string[] })[];
  n_publications: number;
  projects: GroupProjectItem[];
  projects_note: string | null;
  /** SCRUM-140 (ausentes en backends anteriores). */
  publications_by_year?: YearCount[];
  publication_topics?: { name: string; count: number }[];
  citations?: number;
  capabilities?: GroupCapability[];
  coverage_notes?: string[];
};

export type YearCount = { year: number; count: number };
export type GroupCapability = {
  id: number;
  name: string;
  description: string | null;
  kind: "capability" | "service" | "technology" | "infrastructure" | "other";
  source_url: string;
};

/** SCRUM-140: estadísticas de publicaciones, capacidades y avisos (solo con la API; vacíos con Supabase). */
export type GroupExtras = {
  publicationsByYear: YearCount[];
  publicationTopics: { name: string; count: number }[];
  citations: number;
  capabilities: GroupCapability[];
  coverageNotes: string[];
  /** Publicaciones OpenAlex por investigador (id → nº). */
  researcherPublications: Map<number, number>;
};

const EMPTY_EXTRAS: GroupExtras = {
  publicationsByYear: [],
  publicationTopics: [],
  citations: 0,
  capabilities: [],
  coverageNotes: [],
  researcherPublications: new Map(),
};

export type GroupBundle = {
  group: GroupDetail;
  publications: { items: GroupPublicationItem[]; total: number };
  projects: GroupProjectItem[];
  lineSdgs: Map<number, number[]>;
  /** SCRUM-136: palabras clave por línea (vacío si no hay). */
  lineKeywords: Map<number, string[]>;
  /** SCRUM-136: unidad organizativa (null si no tiene o no está cargada). */
  unit: GroupUnit | null;
  /** Aviso de precisión de CORDIS que da la API (null si los datos vienen de Supabase). */
  projectsNote: string | null;
  extras: GroupExtras;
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
      lineKeywords: new Map(g.lines.map((l) => [l.id, l.keywords ?? []])),
      unit: g.unit
        ? {
            name: g.unit.name,
            type: g.unit.type,
            parent: g.unit.parent ? { name: g.unit.parent.name, type: g.unit.parent.type } : null,
          }
        : null,
      projectsNote: g.projects_note,
      extras: {
        publicationsByYear: g.publications_by_year ?? [],
        publicationTopics: g.publication_topics ?? [],
        citations: g.citations ?? 0,
        capabilities: g.capabilities ?? [],
        coverageNotes: g.coverage_notes ?? [],
        researcherPublications: new Map(g.researchers.map((r) => [r.id, r.n_publications ?? 0])),
      },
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
  const [publications, projects, lineSdgs, lineKeywords, unit] = await Promise.all([
    getGroupPublications(id),
    getGroupProjects(id),
    getLineSdgs(id),
    getLineKeywords(id),
    getGroupUnit(id),
  ]);
  return { group, publications, projects, lineSdgs, lineKeywords, unit, projectsNote: null, extras: EMPTY_EXTRAS };
}
