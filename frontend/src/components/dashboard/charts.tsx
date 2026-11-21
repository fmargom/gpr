import { cn } from "@/components/ui";
import type { LabelCount, SdgCount } from "@/types/domain";
import { SDG_SHORT } from "./types";

const nf = new Intl.NumberFormat("es-ES");
const pct = new Intl.NumberFormat("es-ES", { style: "percent", maximumFractionDigits: 0 });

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
}: {
  items: LabelCount[];
  caption: string;
  tone?: "ink" | "chlorophyll" | "ochre";
  max?: number;
  formatLabel?: (label: string) => string;
}) {
  const shown = items.slice(0, max);
  const total = items.reduce((s, i) => s + i.count, 0);
  const top = Math.max(1, ...shown.map((i) => i.count));
  const bar = { ink: "bg-ink", chlorophyll: "bg-chlorophyll", ochre: "bg-ochre" }[tone];
  return (
    <figure className="m-0">
      <figcaption className="folio mb-4 flex justify-between gap-4">
        <span>{caption}</span>
        <span className="tabular">n = {nf.format(total)}</span>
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
              <span className={cn("block h-[3px] -translate-y-px", bar)} style={{ width: `${(item.count / top) * 100}%` }} />
            </span>
          </li>
        ))}
      </ol>
      {items.length > max && (
        <p className="folio mt-4">+ {items.length - max} categorías más</p>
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
    <figure className="m-0">
      <figcaption className="folio mb-4 flex justify-between gap-4">
        <span>Líneas por ODS · Agenda 2030</span>
        <span className="tabular">n = {nf.format(total)}</span>
      </figcaption>
      <div aria-hidden className="grid h-44 grid-cols-17 items-end gap-1 border-b border-ink sm:gap-1.5">
        {Array.from({ length: 17 }, (_, i) => i + 1).map((n) => {
          const c = by.get(n) ?? 0;
          return (
            <div key={n} className="flex h-full flex-col justify-end">
              {c > 0 ? (
                <span
                  className={cn("block w-full", ranked.some((r) => r.sdg === n) ? "bg-chlorophyll" : "bg-ink/80")}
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
            <div key={s.sdg} className="border-t border-chlorophyll pt-2">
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
