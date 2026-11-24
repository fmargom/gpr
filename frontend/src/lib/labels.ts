import type { GroupType, MemberRole } from "@/types/domain";

/** Universidades cargadas (SCRUM-140: las 10). Los códigos coinciden con los que acepta GET /search. */
export const UNIVERSITIES = [
  { code: "UPV", name: "Universitat Politècnica de València", city: "Valencia" },
  { code: "UV", name: "Universitat de València", city: "Valencia" },
  { code: "UC3M", name: "Universidad Carlos III de Madrid", city: "Madrid" },
  { code: "UPM", name: "Universidad Politécnica de Madrid", city: "Madrid" },
  { code: "UGR", name: "Universidad de Granada", city: "Granada" },
  { code: "UA", name: "Universidad de Alicante", city: "Alicante" },
  { code: "UAH", name: "Universidad de Alcalá", city: "Alcalá de Henares" },
  { code: "UBU", name: "Universidad de Burgos", city: "Burgos" },
  { code: "ULE", name: "Universidad de León", city: "León" },
  { code: "UNIRIOJA", name: "Universidad de La Rioja", city: "Logroño" },
] as const;
export type UniversityCode = (typeof UNIVERSITIES)[number]["code"];

export const CITIES = ["Valencia", "Madrid", "Granada", "Alicante", "Alcalá de Henares", "Burgos", "León", "Logroño"] as const;

/** SCRUM-140: tipos de capacidad (capability.kind). */
export const CAPABILITY_KIND_LABEL: Record<string, string> = {
  capability: "Capacidad",
  service: "Servicio",
  technology: "Tecnología",
  infrastructure: "Infraestructura",
  other: "Oferta",
};

export const GROUP_TYPE_LABEL: Record<GroupType, string> = {
  group: "Grupo de investigación",
  institute: "Instituto",
  department: "Departamento",
  centre: "Centro",
  other: "Otra unidad",
};
/** Tipos que se ofrecen como filtro en el explorador. */
export const GROUP_TYPE_FILTERS: GroupType[] = ["group", "institute", "department", "centre"];

export const ROLE_LABEL: Record<MemberRole, string> = {
  director: "Dirección",
  member: "Miembro",
  collaborator: "Colaboración",
  unknown: "Miembro",
};

export const LANGUAGE_LABEL: Record<string, string> = { es: "Castellano", ca: "Valencià", en: "English" };

export const MATCHED_FIELD_LABEL: Record<string, string> = {
  "group.name": "nombre",
  "group.description": "descripción",
  "group.area": "área",
  "line.name": "líneas de investigación",
  "line.description": "descripción de líneas",
  "line.keywords": "palabra clave",
  semantic: "significado (búsqueda semántica)",
};

/** SCRUM-136: tipos de unidad organizativa (organizational_unit.type). */
export const UNIT_TYPE_LABEL: Record<string, string> = {
  faculty: "Facultad",
  school: "Escuela",
  department: "Departamento",
  institute: "Instituto",
  centre: "Centro",
  other: "Unidad",
};

/** «Departamento X · Escuela Y»: la unidad y, si se conoce, la unidad de la que depende. */
export function unitLabel(name?: string | null, parent?: string | null): string | null {
  if (!name) return null;
  return parent && parent !== name ? `${name} · ${parent}` : name;
}

const FUNDER_ES: Record<string, string> = {
  "european commission": "Comisión Europea",
  "european research council": "Consejo Europeo de Investigación",
};
const PROGRAMME_ES: Record<string, string> = {
  HORIZON: "Horizon Europe",
  HE: "Horizon Europe",
  H2020: "Horizonte 2020",
  FP7: "7.º Programa Marco",
};

/**
 * SCRUM-136: «Comisión Europea · Horizon Europe». `funder` puede traer el programa entre paréntesis
 * («European Commission (HORIZON)»); si no hay financiador, null.
 */
export function funderLabel(funder?: string | null, programme?: string | null): string | null {
  if (!funder) return null;
  const m = /^(.*?)\s*\(([^)]*)\)\s*$/.exec(funder.trim());
  const name = (m ? m[1] : funder).trim();
  const prog = (programme ?? (m && m[2] !== "?" ? m[2] : null))?.trim() || null;
  const nameEs = FUNDER_ES[name.toLowerCase()] ?? name;
  const progEs = prog ? (PROGRAMME_ES[prog.toUpperCase()] ?? prog) : null;
  return progEs ? `${nameEs} · ${progEs}` : nameEs;
}

/** Modos de búsqueda del explorador (SCRUM-45). */
export const SEARCH_MODES = [
  { value: "hybrid", label: "Combinada", hint: "Significado y palabras exactas" },
  {
    value: "semantic",
    label: "Por significado",
    hint: "Encuentra temas afines aunque usen otras palabras u otro idioma",
  },
  { value: "lexical", label: "Por palabras", hint: "Solo las palabras de la consulta" },
] as const;

/** Variables del ranking (SCRUM-46) y color de cada una en las gráficas (paleta categórica validada). */
export const COMPONENT_LABEL: Record<string, string> = {
  semantic: "Similitud semántica",
  lexical: "Coincidencia en líneas",
  skills: "Skills del perfil",
  location: "Ubicación",
  activity: "Actividad investigadora",
  opportunity_available: "Oportunidades abiertas",
  capability_match: "Capacidades y servicios",
};
export const COMPONENT_COLOR: Record<string, string> = {
  semantic: "#1d4e89",
  lexical: "#d0601f",
  skills: "#5f8fc9",
  location: "#c99a2e",
  activity: "#5f6674",
  opportunity_available: "#7d5e14",
  capability_match: "#a12c2b",
};
/** Nombre corto de cada variable, para los ejes de los radares pequeños (SCRUM-90). */
export const COMPONENT_LABEL_SHORT: Record<string, string> = {
  semantic: "Semántica",
  lexical: "Líneas",
  skills: "Skills",
  location: "Ubicación",
  activity: "Actividad",
  opportunity_available: "Oportun.",
  capability_match: "Capacidades",
};
/** Gráficos de araña: la alternativa que se mira frente a la recomendación principal (línea discontinua). */
export const COMPARE_COLOR = { selected: "#1d4e89", reference: "#d0601f" } as const;

/** Consultas de ejemplo para los chips de la página de inicio. */
export const EXAMPLE_QUERIES = [
  "Visión por computador",
  "Gestión del agua y cambio climático",
  "Materiales compuestos",
  "Bioinformática y genómica",
  "Economía digital",
  "Computación cuántica",
];

/** Nombres cortos de los ODS (Agenda 2030), para filtros y etiquetas. */
export const SDG_LABEL: Record<number, string> = {
  1: "Fin de la pobreza", 2: "Hambre cero", 3: "Salud y bienestar", 4: "Educación de calidad",
  5: "Igualdad de género", 6: "Agua limpia y saneamiento", 7: "Energía asequible", 8: "Trabajo decente",
  9: "Industria e innovación", 10: "Reducción de desigualdades", 11: "Ciudades sostenibles",
  12: "Producción responsable", 13: "Acción por el clima", 14: "Vida submarina",
  15: "Ecosistemas terrestres", 16: "Paz y justicia", 17: "Alianzas",
};

export const OPPORTUNITY_TYPE_LABEL: Record<string, string> = {
  phd: "Doctorado", postdoc: "Postdoc", contract: "Contrato", grant: "Ayuda",
  internship: "Prácticas", scholarship: "Beca", tfg: "TFG", tfm: "TFM", hosting_offer: "Grupo de acogida",
  other: "Otra",
};
