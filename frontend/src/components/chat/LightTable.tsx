import { Specimen, Tag } from "@/components/ui";
import type { ChatComparison, CompareItem } from "@/types/domain";
import { FieldNote } from "./FieldNote";

const nf = new Intl.NumberFormat("es-ES");

const KPI_ROWS: { key: "groups" | "lines" | "researchers" | "publications" | "projects"; label: string }[] = [
  { key: "groups", label: "Grupos" },
  { key: "lines", label: "Líneas" },
  { key: "researchers", label: "Investigadores" },
  { key: "publications", label: "Publicaciones" },
  { key: "projects", label: "Proyectos" },
];

function kpi(it: CompareItem, key: (typeof KPI_ROWS)[number]["key"]): number | null {
  const v = (it.kpis as Record<string, number | undefined>)[key];
  return typeof v === "number" ? v : null;
}

/**
 * Mesa de luz (SCRUM-116): la comparación de `/chat` (intent=compare) con 2–4 especímenes lado a lado,
 * una tabla de recuentos en mono tabular (se marca el mayor de cada fila) y la conclusión del asistente.
 */
export function LightTable({ comparison: c }: { comparison: ChatComparison }) {
  const items = c.items.slice(0, 4);
  const isGroup = c.kind === "group";
  const rows = KPI_ROWS.filter((r) => items.some((it) => kpi(it, r.key) !== null));
  const hasAffinity = Object.keys(c.topic_affinity ?? {}).length > 0;
  const cols = { gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` };

  return (
    <section aria-label="Comparación" className="rounded-[var(--radius-plate)] border border-ink bg-paper-deep">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-ink px-4 py-3 sm:px-5">
        <p className="folio text-ink">Mesa de luz · {items.length} {isGroup ? "especímenes" : "universidades"}</p>
        {c.topic && <p className="folio text-ink-subtle">Tema: {c.topic}</p>}
      </header>

      {/* Especímenes lado a lado (en móvil, desplazables) */}
      <div className="overflow-x-auto">
        <ol className="grid min-w-[32rem] divide-x divide-rule" style={cols}>
          {items.map((it, i) => (
            <li key={it.id} className="min-w-0 p-3 sm:p-4">
              <p className="folio flex justify-between text-ink-subtle">
                <span>{String.fromCharCode(65 + i)}</span>
                <span className="tabular">{it.university_code}</span>
              </p>
              {isGroup && (
                <Specimen
                  className="mx-auto mt-1 max-h-40 w-auto max-w-[7rem]"
                  data={{
                    id: it.id,
                    lines: kpi(it, "lines") ?? 1,
                    researchers: kpi(it, "researchers") ?? 0,
                    publications: kpi(it, "publications") ?? 0,
                    sdg: it.sdg[0]?.sdg ?? null,
                    active: (kpi(it, "publications") ?? 0) > 0 || (kpi(it, "projects") ?? 0) > 0,
                  }}
                />
              )}
              <p className="mt-2 font-display text-lg leading-tight italic text-balance [font-variation-settings:'opsz'_36]">
                {it.name}
              </p>
              <p className="mt-0.5 text-xs text-ink-muted">{it.city}</p>
              {hasAffinity && c.topic_affinity[it.id] && (
                <Tag tone={c.topic_affinity[it.id] === "alta" ? "chlorophyll" : "outline"} className="mt-2">
                  Afinidad {c.topic_affinity[it.id]}
                </Tag>
              )}
            </li>
          ))}
        </ol>
      </div>

      {/* Tabla de cifras */}
      <div className="overflow-x-auto border-t border-ink">
        <table className="w-full min-w-[32rem] text-sm">
          <caption className="sr-only">Recuentos de los elementos comparados</caption>
          <thead>
            <tr className="border-b border-rule">
              <th scope="col" className="folio w-36 px-4 py-2 text-left font-normal text-ink-subtle sm:px-5">
                Recuento
              </th>
              {items.map((it, i) => (
                <th key={it.id} scope="col" className="folio px-3 py-2 text-right font-normal text-ink-subtle">
                  <span aria-hidden>{String.fromCharCode(65 + i)} · </span>
                  <span className="normal-case tracking-normal">{it.name.length > 24 ? `${it.name.slice(0, 22)}…` : it.name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const vals = items.map((it) => kpi(it, r.key));
              const max = Math.max(...vals.map((v) => v ?? -1));
              const unique = vals.filter((v) => v === max).length === 1 && max > 0;
              return (
                <tr key={r.key} className="border-b border-rule">
                  <th scope="row" className="px-4 py-2 text-left font-normal text-ink-muted sm:px-5">
                    {r.label}
                  </th>
                  {vals.map((v, i) => {
                    const top = unique && v === max;
                    return (
                      <td key={items[i].id} className="tabular px-3 py-2 text-right font-mono text-[0.875rem] text-ink">
                        <span className={top ? "font-medium underline decoration-chlorophyll decoration-2 underline-offset-4" : undefined}>
                          {v === null ? "—" : nf.format(v)}
                        </span>
                        {top && <span className="sr-only"> (el mayor)</span>}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            <tr>
              <th scope="row" className="px-4 py-2 text-left align-top font-normal text-ink-muted sm:px-5">
                Áreas
              </th>
              {items.map((it) => (
                <td key={it.id} className="px-3 py-2 text-right align-top text-xs text-ink-muted">
                  {it.top_areas.slice(0, 2).map((a) => a.label).join(" · ") || "—"}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>

      {c.conclusion && (
        <div className="border-t border-ink px-4 py-4 sm:px-5">
          <p className="folio mb-2 text-ink-subtle">Conclusión del conservador</p>
          <FieldNote text={c.conclusion} />
        </div>
      )}
    </section>
  );
}
