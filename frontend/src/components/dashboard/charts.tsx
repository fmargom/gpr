import { cn } from "@/components/ui";
import type { LabelCount, SdgCount, UniversityStats } from "@/types/domain";
import { SDG_SHORT } from "./types";

const nf = new Intl.NumberFormat("es-ES");
const pct = new Intl.NumberFormat("es-ES", { style: "percent", maximumFractionDigits: 0 });

/** Unidad de un gráfico: [singular, plural]. */
export type Unit = [string, string];

/** «Total: 6.773 publicaciones» — total legible con su unidad (no es un tamaño de muestra). */
function totalLabel(total: number, [one, many]: Unit) {
  return `Total: ${nf.format(total)} ${total === 1 ? one : many}`;
}

/** Aviso sobrio cuando una serie no tiene datos todavía. */
export function EmptyNote({ children }: { children: React.ReactNode }) {
  return <p className="border-t border-dashed border-rule pt-3 text-sm text-ink-muted">{children}</p>;
}

/**
 * Barras horizontales de lámina científica: filete de escala, barra a tinta fina, recuento mono tabular
 * y porcentaje. Es una lista (<ol>) legible por lector de pantalla; las barras son decorativas.
 */
export function LedgerBars({
  items,
  caption,
  tone = "ink",
  max = 8,
  formatLabel = (s) => s,
  unit = ["registro", "registros"],
}: {
  items: LabelCount[];
  caption: string;
  tone?: "ink" | "prussian" | "ochre";
  max?: number;
  formatLabel?: (label: string) => string;
  unit?: Unit;
}) {
  const shown = items.slice(0, max);
  const total = items.reduce((s, i) => s + i.count, 0);
  const top = Math.max(1, ...shown.map((i) => i.count));
  const bar = { ink: "bg-ink", prussian: "bg-prussian", ochre: "bg-ochre" }[tone];
  return (
    <figure className="relative m-0 min-w-0 overflow-hidden">
      <figcaption className="folio mb-4 flex justify-between gap-4">
        <span>{caption}</span>
        <span className="tabular">{totalLabel(total, unit)}</span>
      </figcaption>
      <ol className="space-y-3">
        {shown.map((item, i) => (
          <li key={item.label} className="grid grid-cols-[2rem_1fr_auto] items-baseline gap-x-3 gap-y-1.5">
            <span className="tabular font-mono text-xs text-ink-subtle">{String(i + 1).padStart(2, "0")}</span>
            <span className="min-w-0 text-[0.9375rem] leading-snug text-ink">{formatLabel(item.label)}</span>
            <span className="tabular text-right font-mono text-sm text-ink">
              {nf.format(item.count)}
              <span className="ml-2 text-ink-subtle">{total ? pct.format(item.count / total) : ""}</span>
            </span>
            <span aria-hidden className="col-start-2 col-end-4 block h-px bg-rule">
              <span
                className={cn("block h-[3px] -translate-y-px", bar)}
                style={{ width: `${(item.count / top) * 100}%` }}
              />
            </span>
          </li>
        ))}
      </ol>
      {items.length > max && (
        <p className="folio mt-4">
          Se muestran las {max} principales de {items.length}
        </p>
      )}
    </figure>
  );
}

/**
 * Espectro de los 17 ODS: una columna por objetivo (alto ∝ líneas), como un herbario de barras.
 * Los ODS sin líneas quedan como un filete punteado para que la ausencia también se lea.
 */
export function SdgSpectrum({ items }: { items: SdgCount[] }) {
  const by = new Map(items.map((s) => [s.sdg, s.count]));
  const top = Math.max(1, ...items.map((s) => s.count));
  const total = items.reduce((s, i) => s + i.count, 0);
  const ranked = [...items].sort((a, b) => b.count - a.count).slice(0, 3);
  return (
    <figure className="relative m-0 min-w-0 overflow-hidden">
      <figcaption className="folio mb-4 flex justify-between gap-4">
        <span>Líneas por ODS · Agenda 2030</span>
        <span className="tabular">{totalLabel(total, ["asignación línea–ODS", "asignaciones línea–ODS"])}</span>
      </figcaption>
      <div aria-hidden className="grid h-44 grid-cols-17 items-end gap-1 border-b border-ink sm:gap-1.5">
        {Array.from({ length: 17 }, (_, i) => i + 1).map((n) => {
          const c = by.get(n) ?? 0;
          return (
            <div key={n} className="flex h-full flex-col justify-end">
              {c > 0 ? (
                <span
                  className={cn("block w-full", ranked.some((r) => r.sdg === n) ? "bg-prussian" : "bg-ink/80")}
                  style={{ height: `${Math.max(3, (c / top) * 100)}%` }}
                />
              ) : (
                <span className="block w-full border-t border-dotted border-ink-subtle" />
              )}
            </div>
          );
        })}
      </div>
      <div aria-hidden className="mt-2 grid grid-cols-17 gap-1 sm:gap-1.5">
        {Array.from({ length: 17 }, (_, i) => (
          <span key={i} className="tabular text-center font-mono text-[10px] text-ink-subtle">
            {i + 1}
          </span>
        ))}
      </div>
      <table className="sr-only">
        <caption>Líneas de investigación por Objetivo de Desarrollo Sostenible</caption>
        <thead>
          <tr>
            <th scope="col">ODS</th>
            <th scope="col">Líneas</th>
          </tr>
        </thead>
        <tbody>
          {items.map((s) => (
            <tr key={s.sdg}>
              <th scope="row">
                ODS {s.sdg} · {SDG_SHORT[s.sdg] ?? ""}
              </th>
              <td>{s.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {ranked.length > 0 && (
        <dl className="mt-6 grid gap-3 sm:grid-cols-3">
          {ranked.map((s) => (
            <div key={s.sdg} className="border-t border-prussian pt-2">
              <dt className="folio">ODS {s.sdg}</dt>
              <dd className="mt-1 text-sm text-ink">
                {SDG_SHORT[s.sdg]} <span className="tabular ml-1 font-mono text-ink-muted">{nf.format(s.count)}</span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </figure>
  );
}

/**
 * SCRUM-140: cobertura de los datos de una universidad. Cada fila es una proporción (barra a tinta sobre filete);
 * las que no son proporciones (capacidades, vínculos con oportunidades) se muestran solo como recuento.
 */
export function CoverageLedger({
  kpis,
  coverage,
}: {
  kpis: { groups: number; researchers: number };
  coverage: NonNullable<UniversityStats["coverage"]>;
}) {
  const rows: { label: string; part: number; whole?: number }[] = [
    { label: "Grupos con investigadores", part: coverage.groups_with_researchers, whole: kpis.groups },
    { label: "Grupos con publicaciones", part: coverage.groups_with_publications, whole: kpis.groups },
    { label: "Investigadores en OpenAlex", part: coverage.researchers_with_publications, whole: kpis.researchers },
    { label: "Capacidades y servicios", part: coverage.capabilities },
    { label: "Vínculos con oportunidades", part: coverage.opportunity_links },
  ];
  return (
    <figure className="relative m-0 min-w-0 overflow-hidden">
      <figcaption className="folio mb-4">Cobertura de los datos</figcaption>
      <ul className="space-y-3">
        {rows.map((r) => {
          const share = r.whole ? r.part / r.whole : null;
          return (
            <li key={r.label} className="grid grid-cols-[1fr_auto] items-baseline gap-x-3 gap-y-1.5">
              <span className="text-[0.9375rem] text-ink">{r.label}</span>
              <span className="tabular text-right font-mono text-sm text-ink">
                {r.part ? nf.format(r.part) : "—"}
                {share !== null && <span className="ml-2 text-ink-subtle">{pct.format(share)}</span>}
              </span>
              {share !== null && (
                <span aria-hidden className="col-span-2 block h-px bg-rule">
                  <span
                    className={cn("block h-[3px] -translate-y-px", share < 0.5 ? "bg-oxide" : "bg-prussian")}
                    style={{ width: `${Math.min(100, share * 100)}%` }}
                  />
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

/**
 * SCRUM-140: publicaciones por año como anillos de crecimiento: una columna por año (alto ∝ publicaciones), los
 * años sin publicaciones quedan como filete punteado. Tabla equivalente para lector de pantalla.
 */
export function YearRings({
  items,
  caption = "Publicaciones por año · OpenAlex",
  unit = ["publicación", "publicaciones"],
}: {
  items: { year: number; count: number }[];
  caption?: string;
  unit?: Unit;
}) {
  if (items.length === 0) return null;
  const last = Math.max(...items.map((i) => i.year));
  const first = Math.max(Math.min(...items.map((i) => i.year)), last - 14);
  const by = new Map(items.map((i) => [i.year, i.count]));
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const top = Math.max(1, ...years.map((y) => by.get(y) ?? 0));
  const total = items.reduce((s, i) => s + i.count, 0);
  const peak = years.reduce((a, y) => ((by.get(y) ?? 0) > (by.get(a) ?? 0) ? y : a), years[0]);
  return (
    <figure className="relative m-0 min-w-0 overflow-hidden">
      <figcaption className="folio mb-4 flex justify-between gap-4">
        <span>{caption}</span>
        <span className="tabular">{totalLabel(total, unit)}</span>
      </figcaption>
      <div
        aria-hidden
        className="grid h-36 items-end gap-[3px] border-b border-ink sm:gap-1"
        style={{ gridTemplateColumns: `repeat(${years.length}, minmax(0, 1fr))` }}
      >
        {years.map((y) => {
          const c = by.get(y) ?? 0;
          return (
            <div key={y} className="flex h-full flex-col justify-end" title={`${y}: ${c}`}>
              {c > 0 ? (
                <span
                  className={cn("block w-full", y === peak ? "bg-prussian" : "bg-ink/80")}
                  style={{ height: `${Math.max(3, (c / top) * 100)}%` }}
                />
              ) : (
                <span className="block w-full border-t border-dotted border-ink-subtle" />
              )}
            </div>
          );
        })}
      </div>
      <div aria-hidden className="tabular mt-2 flex justify-between font-mono text-[10px] text-ink-subtle">
        <span>{first}</span>
        <span>
          pico {peak} · {nf.format(by.get(peak) ?? 0)}
        </span>
        <span>{last}</span>
      </div>
      <table className="sr-only">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Año</th>
            <th scope="col">Publicaciones</th>
          </tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.year}>
              <th scope="row">{i.year}</th>
              <td>{i.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
