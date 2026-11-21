import type { Metadata } from "next";
import { Suspense } from "react";
import { Comparator } from "@/components/compare/Comparator";
import { GerminatingPlate } from "@/components/ui";

export const metadata: Metadata = {
  title: "Comparar",
  description: "Compara de dos a cuatro grupos de investigación o universidades sobre una mesa de luz.",
};

// SCRUM-120: comparador «mesa de luz». Acepta ?ids=1,2 (grupos) y ?u=UPV,UC3M (universidades).
export default function CompararPage() {
  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-12 sm:px-8 sm:pt-16">
      <header className="pb-12">
        <p className="folio text-ink-subtle">Herbario · Comparador</p>
        <h1 className="mt-4 max-w-[16ch] font-display text-display font-light tracking-[-0.03em] [font-variation-settings:'opsz'_144,'SOFT'_50]">
          A <em className="text-chlorophyll">contraluz</em>
        </h1>
        <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
          Pon de dos a cuatro grupos o universidades sobre la mesa de luz: lo que comparten se superpone, lo que
          los distingue se transparenta.
        </p>
      </header>
      <Suspense fallback={<GerminatingPlate />}>
        <Comparator />
      </Suspense>
    </div>
  );
}
