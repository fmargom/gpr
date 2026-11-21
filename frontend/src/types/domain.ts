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

export type OpportunityType = "phd" | "postdoc" | "contract" | "grant" | "internship" | "scholarship" | "other";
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
