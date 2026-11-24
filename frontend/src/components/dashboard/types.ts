export type GroupSpecimen = {
  id: number;
  name: string;
  acronym: string | null;
  area: string | null;
  groupType: string;
  officialUrl: string;
  retrievedAt: string;
  lines: number;
  researchers: number;
};

/** Nombres cortos de los 17 ODS de la Agenda 2030. */
export const SDG_SHORT: Record<number, string> = {
  1: "Fin de la pobreza",
  2: "Hambre cero",
  3: "Salud y bienestar",
  4: "Educación de calidad",
  5: "Igualdad de género",
  6: "Agua limpia",
  7: "Energía asequible",
  8: "Trabajo decente",
  9: "Industria e innovación",
  10: "Menos desigualdades",
  11: "Ciudades sostenibles",
  12: "Consumo responsable",
  13: "Acción por el clima",
  14: "Vida submarina",
  15: "Ecosistemas terrestres",
  16: "Paz y justicia",
  17: "Alianzas",
};
