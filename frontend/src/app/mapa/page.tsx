import type { Metadata } from "next";
import { ResearchMap } from "@/components/map/ResearchMap";

export const metadata: Metadata = {
  title: "Mapa",
  description: "Busca un área o tema y mira en qué universidades hay grupos de investigación y oportunidades abiertas.",
};

// SCRUM-143: mapa de la investigación con búsqueda por área o tema (?q=).
export default async function MapaPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = (await searchParams).q?.trim() ?? "";
  return <ResearchMap initialQuery={q} />;
}
