import Link from "next/link";
import { Specimen, cn } from "@/components/ui";
import type { GroupSpecimen } from "./types";

/**
 * Mini-ramillete: 3–5 especímenes de los grupos más activos de una universidad, sin anotar y sin animar
 * (es una vista de índice). Cada espécimen se dibuja con los datos reales del grupo (DESIGN.md §7).
 */
export function Bouquet({ groups, className }: { groups: GroupSpecimen[]; className?: string }) {
  if (groups.length === 0) return null;
  return (
    <ul aria-label="Especímenes representativos" className={cn("flex items-end gap-1", className)}>
      {groups.map((g) => (
        <li key={g.id} className="w-1/5 min-w-0 max-w-20">
          <Specimen
            animate={false}
            data={{ id: g.id, lines: g.lines, researchers: g.researchers, publications: 0, active: true }}
            title={`${g.name}: ${g.lines} líneas, ${g.researchers} investigadores`}
            className="h-auto w-full"
          />
        </li>
      ))}
    </ul>
  );
}

/** Rejilla de especímenes del detalle: cada grupo con su lámina, etiqueta mínima y enlace a su ficha. */
export function SpecimenGrid({ groups, university }: { groups: GroupSpecimen[]; university: string }) {
  return (
    <ol className="grid grid-cols-2 gap-px border border-rule bg-rule sm:grid-cols-3 lg:grid-cols-4">
      {groups.map((g, i) => (
        <li key={g.id} className="group/sp relative bg-paper-deep p-4">
          <Specimen
            figure={i + 1}
            annotated
            data={{ id: g.id, lines: g.lines, researchers: g.researchers, publications: 0, active: true }}
            className="mx-auto h-auto w-full max-w-48"
          />
          <div className="mt-3 border-t border-ink pt-2">
            <p className="tabular font-mono text-[11px] tracking-wide text-ink-subtle">
              {university}·{String(g.id).padStart(4, "0")}
            </p>
            <h3 className="mt-1 font-display text-lg leading-tight font-light italic">
              <Link
                href={`/grupos/${g.id}`}
                className="after:absolute after:inset-0 hover:text-chlorophyll focus-visible:text-chlorophyll"
              >
                {g.acronym ? `${g.acronym} — ` : ""}
                {g.name}
              </Link>
            </h3>
            <p className="tabular mt-2 font-mono text-xs text-ink-muted">
              {g.lines} lín. · {g.researchers} inv.
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}
