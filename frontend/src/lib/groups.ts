/**
 * Detalle de grupo (SCRUM-65): UNA consulta a Supabase que embebe la universidad, las líneas y los
 * investigadores (a través de la tabla N:M group_researcher). Se listan columnas explícitas porque
 * embedding y search_tsv no son legibles por el rol anon (db/rls.sql).
 */
import type { MemberRole } from "@/types/domain";
import { getSupabase } from "./supabase";

export const GROUP_DETAIL_SELECT = `
  id, name, acronym, group_type, description, area, parent_unit, website, language,
  official_url, source_url, retrieved_at,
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
