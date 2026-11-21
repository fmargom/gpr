import type { SdgChartData } from "@/lib/report";

/**
 * Impacto social (SCRUM-92): Objetivos de Desarrollo Sostenible a los que se vinculan las líneas de cada
 * alternativa. La barra es el número de líneas; los números remiten a las alternativas del informe.
 */
export function SdgList({ data }: { data: SdgChartData }) {
  if (data.goals.length === 0) return null;
  const max = Math.max(...data.goals.map((g) => g.groups.reduce((a, x) => a + x.lines, 0)));
  return (
    <figure className="rounded-xl border border-line bg-white p-4">
      <figcaption className="font-medium text-ink">ODS a los que contribuyen las alternativas</figcaption>
      <ul className="mt-3 space-y-2">
        {data.goals.map((g) => {
          const total = g.groups.reduce((a, x) => a + x.lines, 0);
          return (
            <li key={g.sdg} className="grid grid-cols-[minmax(0,14rem)_1fr] items-center gap-3 text-sm">
              <span className="truncate text-ink" title={g.name}>
                <span className="mr-1.5 inline-block w-14 rounded bg-surface px-1 text-center text-xs font-semibold text-muted">
                  ODS {g.sdg}
                </span>
                {g.name}
              </span>
              <span className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-3 rounded-r bg-brand"
                  style={{ width: `${Math.max(4, (70 * total) / max)}%` }}
                />
                <span className="whitespace-nowrap text-xs text-muted">
                  {total} {total === 1 ? "línea" : "líneas"} · alternativas {g.groups.map((x) => x.n).join(", ")}
                </span>
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-xs text-subtle">
        Clasificación automática por similitud de texto con la descripción de cada ODS; las líneas sin un ODS claro no
        se etiquetan. Es orientativa.
      </p>
    </figure>
  );
}
