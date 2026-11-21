import type { Metadata } from "next";
import { Atlas } from "@/components/map/Atlas";

export const metadata: Metadata = {
  title: "Atlas del herbario",
  description: "Mapa a tinta de las universidades españolas, sus áreas y grupos, con el micelio de colaboraciones.",
};

// SCRUM-121: atlas del herbario. Mapa SVG propio (sin teselas) + capa micelio (/network).
export default function MapaPage() {
  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-10 pb-20 sm:px-8 sm:pt-16 sm:pb-28">
      <header className="mb-10 grid gap-6 lg:grid-cols-12">
        <p className="folio text-ink-subtle lg:col-span-3">§ Atlas · Lám. I</p>
        <div className="lg:col-span-9">
          <h1 className="font-display text-display font-light tracking-[-0.03em] [font-variation-settings:'opsz'_144,'SOFT'_50]">
            Atlas del <em className="text-chlorophyll">herbario</em>
          </h1>
          <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
            La investigación española, recolectada sobre el mapa. Abre una universidad para ver sus áreas y sus grupos
            como especímenes; el micelio une a los grupos que comparten proyectos o publicaciones.
          </p>
        </div>
      </header>
      <Atlas />
    </div>
  );
}
