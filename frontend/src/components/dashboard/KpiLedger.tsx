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

/**
 * Libro de cifras compacto (índice): cinco filas mono tabulares con filete punteado.
 * Las cifras no disponibles se muestran como «—» con una nota, nunca como 0.
 */
export function KpiLedger({ kpis, className }: { kpis?: UniversityKpis | null; className?: string }) {
  return (
    <dl className={cn("divide-y divide-dotted divide-rule border-y border-ink", className)}>
      {KPI_FIELDS.map(({ key, label }) => {
        const v = kpis?.[key];
        const pending = isPending(key, v);
        return (
          <div key={key} className="flex items-baseline justify-between gap-4 py-1.5">
            <dt className="folio">{label}</dt>
            <dd className="tabular font-mono text-sm text-ink">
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
