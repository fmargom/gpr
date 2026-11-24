// Valores permitidos por los CHECK de db/create_schema.sql. supabase gen types los genera como `string`,
// así que se definen aquí (y no en supabase.ts, que se regenera).
export type GroupType = "group" | "institute" | "department" | "centre" | "other";
export type MemberRole = "director" | "member" | "collaborator" | "unknown";

// --- Contratos de API (SCRUM-99): /universities, /universities/{code}/stats, /compare, /opportunities ---
// Espejo de los modelos Pydantic de backend/app/universities.py, compare.py y opportunities.py.
export type UniversitySummary = {
  code: string;
  name: string;
  short_name: string | null;
  city: string;
  region: string | null;
  website: string | null;
  ror_id: string | null;
  latitude: number | null;
  longitude: number | null;
  image_url: string | null;
  image_credit: string | null;
  logo_url: string | null;
  groups: number;
};

export type LabelCount = { label: string; count: number };
export type SdgCount = { sdg: number; count: number };

export type UniversityKpis = {
  groups: number;
  lines: number;
  researchers: number;
  publications: number;
  projects: number;
};

export type UniversityStats = {
  code: string;
  name: string;
  kpis: UniversityKpis;
  top_areas: LabelCount[];
  sdg: SdgCount[];
  cities: LabelCount[];
  group_types: LabelCount[];
  /** SCRUM-140: cobertura por tipo de dato, publicaciones por año y avisos de limitaciones. */
  coverage?: {
    groups_with_researchers: number;
    groups_with_publications: number;
    researchers_with_publications: number;
    capabilities: number;
    opportunity_links: number;
  } | null;
  publications_by_year?: { year: number; count: number }[];
  notes?: string[];
};

export type GroupKpis = Omit<UniversityKpis, "groups">;

export type CompareItem = {
  id: string;
  name: string;
  university_code: string;
  city: string;
  kpis: UniversityKpis | GroupKpis;
  top_areas: LabelCount[];
  sdg: SdgCount[];
};

export type CompareResponse = { kind: "university" | "group"; items: CompareItem[] };

export type OpportunityType =
  | "phd" | "postdoc" | "contract" | "grant" | "internship" | "scholarship" | "tfg" | "tfm" | "hosting_offer" | "other";
export type OpportunityStatus = "open" | "upcoming" | "closed";

export type Opportunity = {
  id: number;
  type: OpportunityType;
  title: string;
  organization: string | null;
  description: string | null;
  eligibility: string | null;
  level: string | null;
  location: string | null;
  deadline: string | null; // ISO yyyy-mm-dd
  status: OpportunityStatus;
  url: string;
  source: string;
  group_ids: number[];
  score: number | null;
  /** SCRUM-127 (OPP-13/14): quién puede optar e incertidumbre de la recomendación. */
  eligibility_summary?: string;
  uncertainty?: "alta" | "media" | "baja";
};

export type OpportunitiesResponse = { total: number; items: Opportunity[] };

/** Tipo de elemento del comparador (SCRUM-120). */
export type CompareKind = CompareResponse["kind"];
/** Elemento elegido en el selector del comparador antes de pedir /compare. */
export type CompareSelection = { id: string; name: string; hint?: string };

// --- Asistente (SCRUM-122): campos de POST /chat para comparar y oportunidades ---
export type ChatIntent = "recommend" | "compare" | "opportunities";
export type TopicAffinity = "alta" | "media" | "baja";

/** `comparison` de /chat: lo mismo que GET /compare más el tema, la afinidad con él y la conclusión. */
export type ChatComparison = CompareResponse & {
  topic: string | null;
  topic_affinity: Record<string, TopicAffinity>;
  conclusion: string;
};
// --- SCRUM-117: explorador y ficha de grupo (lecturas de Supabase) ---
/** Datos mínimos para dibujar el espécimen de un grupo y filtrar en el explorador. */
export type GroupSpecimenSummary = {
  id: number;
  area: string | null;
  active: boolean;
  lines: number;
  researchers: number;
  publications: number;
  /** ODS más frecuente entre sus líneas (null si ninguna está clasificada). */
  sdg: number | null;
  /** Todos los ODS de sus líneas, sin repetir. */
  sdgs: number[];
};

export type GroupPublicationItem = {
  id: number;
  title: string;
  year: number | null;
  venue: string | null;
  doi: string | null;
  url: string | null;
  cited_by_count: number;
  /** SCRUM-140: temas OpenAlex (solo desde la API). */
  topics?: string[];
};

export type GroupProjectItem = {
  id: number;
  title: string;
  acronym: string | null;
  programme: string | null;
  start_date: string | null;
  end_date: string | null;
  url: string | null;
  source: string;
  role: string;
  /** SCRUM-136: financiador («European Commission», «Agencia Estatal de Investigación»…). */
  funder?: string | null;
};

/** SCRUM-136: unidad organizativa de una universidad (GET /universities/{code}/units). */
export type OrgUnit = {
  id: number;
  name: string;
  type: string;
  parent_unit_id: number | null;
  groups: number;
};


// --- /network (SCRUM-121): grafo micelio de grupos que comparten proyectos o publicaciones ---
export type NetworkNode = {
  id: number;
  name: string;
  acronym: string | null;
  university_code: string;
  area: string | null;
  lines: number;
  researchers: number;
  publications: number;
  projects: number;
};

export type NetworkEdge = {
  source: number;
  target: number;
  shared_projects: number;
  shared_publications: number;
  weight: number;
};

export type NetworkResponse = { nodes: NetworkNode[]; edges: NetworkEdge[]; truncated: boolean };
