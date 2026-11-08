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
};

/** Consultas de ejemplo para los chips de la página de inicio. */
export const EXAMPLE_QUERIES = [
  "Visión por computador",
  "Gestión del agua y cambio climático",
  "Materiales compuestos",
  "Bioinformática y genómica",
  "Economía digital",
  "Computación cuántica",
];
