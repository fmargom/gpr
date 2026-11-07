import type { Metadata } from "next";
import { Suspense } from "react";
import { Explorer } from "@/components/Explorer";
import { ResultSkeleton } from "@/components/States";

export const metadata: Metadata = { title: "Explorar resultados" };

// SCRUM-64: explorador de resultados con filtros (universidad, ciudad y tipo), ordenado por relevancia.
export default function ExplorarPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <Suspense fallback={<ResultSkeleton />}>
        <Explorer />
      </Suspense>
    </div>
  );
}
