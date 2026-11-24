import { ChevronRight } from "lucide-react";
import Link from "next/link";
import type { GroupSpecimen } from "./types";

/** Lista de grupos destacados de una universidad (SCRUM-143): nombre, área y cifras, con enlace a su ficha. */
export function SpecimenGrid({ groups }: { groups: GroupSpecimen[]; university?: string }) {
  return (
    <ol className="divide-y divide-rule overflow-hidden rounded-[var(--radius-plate)] border border-rule bg-paper">
      {groups.map((g) => (
        <li key={g.id} className="group relative flex items-center gap-4 px-4 py-3 transition-colors hover:bg-paper-deep">
          <div className="min-w-0 flex-1">
            <h3 className="truncate text-[0.9375rem] font-medium">
              <Link href={`/grupos/${g.id}`} className="after:absolute after:inset-0">
                {g.name}
              </Link>
              {g.acronym && <span className="ml-2 text-sm font-normal text-ink-subtle">{g.acronym}</span>}
            </h3>
            {g.area && <p className="truncate text-sm text-ink-subtle">{g.area}</p>}
          </div>
          <p className="tabular hidden shrink-0 text-sm text-ink-muted sm:block">
            {g.lines} líneas · {g.researchers} investigadores
          </p>
          <ChevronRight aria-hidden className="size-4 shrink-0 text-ink-subtle group-hover:text-ink" />
        </li>
      ))}
    </ol>
  );
}
