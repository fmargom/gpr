import type { GroupType, MemberRole } from "@/types/domain";

/** Universidades del MVP (D-09). Los códigos coinciden con los que acepta GET /search. */
export const UNIVERSITIES = [
  { code: "UPV", name: "Universitat Politècnica de València", city: "Valencia" },
  { code: "UV", name: "Universitat de València", city: "Valencia" },
  { code: "UC3M", name: "Universidad Carlos III de Madrid", city: "Madrid" },
] as const;
export type UniversityCode = (typeof UNIVERSITIES)[number]["code"];

export const CITIES = ["Valencia", "Madrid"] as const;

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
  semantic: "significado (búsqueda semántica)",
};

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
};
export const COMPONENT_COLOR: Record<string, string> = {
  semantic: "#2a78d6",
  lexical: "#eb6834",
  skills: "#1baf7a",
  location: "#eda100",
  activity: "#8a5cd6",
};
/** Nombre corto de cada variable, para los ejes de los radares pequeños (SCRUM-90). */
export const COMPONENT_LABEL_SHORT: Record<string, string> = {
  semantic: "Semántica",
  lexical: "Líneas",
  skills: "Skills",
  location: "Ubicación",
  activity: "Actividad",
};
/** Gráficos de araña: la alternativa que se mira frente a la recomendación principal (línea discontinua). */
export const COMPARE_COLOR = { selected: "#2a78d6", reference: "#eb6834" } as const;

/** Consultas de ejemplo para los chips de la página de inicio. */
export const EXAMPLE_QUERIES = [
  "Visión por computador",
  "Gestión del agua y cambio climático",
  "Materiales compuestos",
  "Bioinformática y genómica",
  "Economía digital",
  "Computación cuántica",
];
