import type { Metadata } from "next";
import { Suspense } from "react";
import { Comparator } from "@/components/compare/Comparator";
import { GerminatingPlate } from "@/components/ui";

export const metadata: Metadata = {
  title: "Comparar",
  description: "Compara de dos a cuatro grupos de investigación o universidades.",
};

// SCRUM-120 / SCRUM-143: comparador. Acepta ?ids=1,2 (grupos) y ?u=UPV,UC3M (universidades).
export default function CompararPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 pt-10 sm:px-8 sm:pt-14">
      <header className="max-w-3xl pb-8">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Comparar</h1>
        <p className="mt-2 text-[0.9375rem] leading-relaxed text-ink-muted">
          Elige de dos a cuatro grupos o universidades y compara sus cifras, sus líneas en común y sus ODS.
        </p>
      </header>
      <Suspense fallback={<GerminatingPlate />}>
        <Comparator />
      </Suspense>
    </div>
  );
}
