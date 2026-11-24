import type { Metadata } from "next";
import { Suspense } from "react";
import { Explorer } from "@/components/Explorer";
import { GerminatingPlate } from "@/components/ui";

export const metadata: Metadata = { title: "Explorar la colección" };

// SCRUM-117: explorador como colección del herbario (búsqueda, fichero de filtros, rejilla de especímenes).
export default function ExplorarPage() {
  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-10 pb-20 sm:px-8 sm:pt-16 sm:pb-28">
      <Suspense fallback={<GerminatingPlate label="Abriendo la colección…" />}>
        <Explorer />
      </Suspense>
    </div>
  );
}
