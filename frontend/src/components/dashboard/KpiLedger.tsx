import { cn } from "@/components/ui";
import type { UniversityKpis } from "@/types/domain";

const nf = new Intl.NumberFormat("es-ES");

export const KPI_FIELDS: { key: keyof UniversityKpis; label: string }[] = [
  { key: "groups", label: "Grupos" },
  { key: "lines", label: "Líneas" },
  { key: "researchers", label: "Investigadores" },
  { key: "publications", label: "Publicaciones" },
  { key: "projects", label: "Proyectos" },
];

/** Un recuento de 0 en publicaciones/proyectos significa «aún no cargado», no «ninguno». */
export function isPending(key: keyof UniversityKpis, value: number | undefined): boolean {
  return value === undefined || ((key === "publications" || key === "projects") && value === 0);
}

/** Cifras clave de una universidad. Las no disponibles se muestran como «—», nunca como 0. */
export function KpiLedger({ kpis, className }: { kpis?: UniversityKpis | null; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-5 gap-2", className)}>
      {KPI_FIELDS.map(({ key, label }) => {
        const v = kpis?.[key];
        const pending = isPending(key, v);
        return (
          <div key={key} className="min-w-0">
            <dt className="truncate text-xs text-ink-subtle">{label}</dt>
            <dd className="tabular mt-0.5 text-[0.9375rem] font-semibold text-ink">
              {pending ? (
                <span className="text-ink-subtle" title="Dato aún no cargado">
                  —<span className="sr-only"> dato aún no cargado</span>
                </span>
              ) : (
                nf.format(v!)
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
