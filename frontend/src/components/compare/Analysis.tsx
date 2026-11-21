import { Tag } from "@/components/ui";
import type { CompareItem, CompareKind } from "@/types/domain";
import { KIND_LABEL, KPI_LABEL, LAYERS, SDG_NAME } from "./api";
import { LayerSwatch } from "./LightTable";

const nf = new Intl.NumberFormat("es-ES");

export function kpiKeys(items: CompareItem[]): string[] {
  const keys = ["groups", "lines", "researchers", "publications", "projects"];
  return keys.filter((k) => items.every((it) => typeof (it.kpis as Record<string, number>)[k] === "number"));
}
const val = (it: CompareItem, k: string) => (it.kpis as Record<string, number>)[k] ?? 0;

/** Tabla comparativa: cifras en mono tabular; la mayor de cada fila, con filete clorofila y «máx.». */
export function CompareTable({ items }: { items: CompareItem[] }) {
  const keys = kpiKeys(items);
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[32rem] border-collapse text-left">
        <caption className="sr-only">Recuentos por elemento; se marca el mayor de cada fila.</caption>
        <thead>
          <tr className="border-b border-ink">
            <th scope="col" className="folio py-3 pr-4 font-normal text-ink-subtle">
              Recuento
            </th>
            {items.map((it, i) => (
              <th key={it.id} scope="col" className="py-3 pr-4 align-bottom font-normal">
                <LayerSwatch index={i} />
                <span className="mt-1 block max-w-[18ch] text-sm leading-snug text-ink">{it.name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {keys.map((k) => {
            const max = Math.max(...items.map((it) => val(it, k)));
            const tie = items.filter((it) => val(it, k) === max).length === items.length;
            return (
              <tr key={k} className="border-b border-rule">
                <th scope="row" className="py-4 pr-4 text-sm font-normal text-ink-muted">
                  {KPI_LABEL[k]}
                </th>
                {items.map((it) => {
                  const best = !tie && max > 0 && val(it, k) === max;
                  return (
                    <td key={it.id} className="py-4 pr-4">
                      <span
                        className={
                          best
                            ? "tabular border-b-2 border-chlorophyll font-mono text-2xl text-ink"
                            : "tabular font-mono text-2xl text-ink-muted"
                        }
                      >
                        {nf.format(val(it, k))}
                      </span>
                      {best && <span className="folio ml-2 text-chlorophyll">máx.</span>}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Araña compartida: cada eje es un recuento normalizado al máximo del grupo comparado (1 = el mayor).
 * Una serie por capa, trazo a tinta/acentos con patrón distinto y lavado muy tenue. Sin glow ni degradados.
 */
export function SharedRadar({ items }: { items: CompareItem[] }) {
  const keys = kpiKeys(items);
  if (keys.length < 3) return null;
  const S = 320, C = S / 2, R = 118;
  const angle = (i: number) => -Math.PI / 2 + (i * 2 * Math.PI) / keys.length;
  const pt = (i: number, r: number) => [C + Math.cos(angle(i)) * r, C + Math.sin(angle(i)) * r] as const;
  const max = Object.fromEntries(keys.map((k) => [k, Math.max(1, ...items.map((it) => val(it, k)))]));

  return (
    <figure>
      <svg viewBox={`0 0 ${S} ${S}`} className="mx-auto block w-full max-w-md overflow-visible" role="img"
        aria-label={`Gráfico de araña: ${items.map((it) => `${it.name}: ${keys.map((k) => `${KPI_LABEL[k]} ${nf.format(val(it, k))}`).join(", ")}`).join("; ")}.`}>
        {[0.25, 0.5, 0.75, 1].map((f) => (
          <polygon key={f} points={keys.map((_, i) => pt(i, R * f).join(",")).join(" ")} fill="none"
            stroke="var(--rule)" strokeWidth={f === 1 ? 1 : 0.6} />
        ))}
        {keys.map((k, i) => {
          const [x, y] = pt(i, R);
          const [lx, ly] = pt(i, R + 22);
          return (
            <g key={k}>
              <line x1={C} y1={C} x2={x} y2={y} stroke="var(--rule)" strokeWidth={0.6} />
              <text x={lx} y={ly} textAnchor={Math.abs(lx - C) < 4 ? "middle" : lx > C ? "start" : "end"}
                dominantBaseline="middle" fontFamily="var(--font-mono)" fontSize={11} fill="var(--ink-subtle)"
                style={{ textTransform: "uppercase", letterSpacing: "0.08em" }}>
                {KPI_LABEL[k]}
              </text>
            </g>
          );
        })}
        {items.map((it, s) => {
          const l = LAYERS[s];
          const pts = keys.map((k, i) => pt(i, R * (val(it, k) / max[k])).join(",")).join(" ");
          return (
            <g key={it.id}>
              <polygon points={pts} fill={l.color} fillOpacity={0.06} stroke={l.color} strokeWidth={1.25}
                strokeDasharray={l.dash} strokeLinejoin="round" />
              {keys.map((k, i) => {
                const [x, y] = pt(i, R * (val(it, k) / max[k]));
                return <circle key={k} cx={x} cy={y} r={2.2} fill="var(--paper)" stroke={l.color} strokeWidth={1} />;
              })}
            </g>
          );
        })}
      </svg>
      <figcaption className="folio mt-4 text-center text-ink-subtle">
        Cada eje, relativo al mayor de la mesa (borde exterior = 100 %)
      </figcaption>
    </figure>
  );
}

/** Líneas (o áreas, en universidades) en común y propias de cada elemento, a partir de top_areas. */
export function SharedLines({ items, kind }: { items: CompareItem[]; kind: CompareKind }) {
  const sets = items.map((it) => new Set(it.top_areas.map((a) => a.label)));
  const common = [...sets[0]].filter((l) => sets.every((s) => s.has(l)));
  const commonSet = new Set(common);
  const unit = kind === "group" ? "categorías de líneas" : "áreas";
  return (
    <div className="grid gap-10 lg:grid-cols-12">
      <div className="lg:col-span-4">
        <h3 className="folio text-ink-subtle">En común · {common.length}</h3>
        {common.length ? (
          <ul className="mt-4 flex flex-wrap gap-2">
            {common.map((l) => (
              <li key={l}><Tag tone="chlorophyll">{l}</Tag></li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 max-w-[40ch] text-ink-muted">
            No comparten {unit} entre las más frecuentes: son perfiles complementarios, no rivales.
          </p>
        )}
      </div>
      <ul className="grid gap-8 sm:grid-cols-2 lg:col-span-8">
        {items.map((it, i) => {
          const own = it.top_areas.filter((a) => !commonSet.has(a.label));
          return (
            <li key={it.id} className="border-t border-ink pt-3">
              <h3 className="flex items-center gap-2 text-sm text-ink">
                <LayerSwatch index={i} /> <span className="truncate">Solo {it.name}</span>
              </h3>
              {own.length ? (
                <ul className="mt-3 space-y-1.5">
                  {own.slice(0, 6).map((a) => (
                    <li key={a.label} className="flex items-baseline justify-between gap-3 text-ink-muted">
                      <span>{a.label}</span>
                      <span className="tabular font-mono text-sm text-ink-subtle">{nf.format(a.count)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-3 text-sm text-ink-subtle">Nada propio entre sus {unit} principales.</p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** ODS: matriz 17 × n, punto proporcional al nº de líneas etiquetadas con cada ODS. */
export function SdgMatrix({ items }: { items: CompareItem[] }) {
  const present = [...new Set(items.flatMap((it) => it.sdg.map((s) => s.sdg)))].sort((a, b) => a - b);
  if (!present.length)
    return <p className="text-ink-muted">Ninguno de los elementos tiene líneas etiquetadas con ODS.</p>;
  const max = Math.max(1, ...items.flatMap((it) => it.sdg.map((s) => s.count)));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[28rem] border-collapse text-left">
        <caption className="sr-only">Líneas por Objetivo de Desarrollo Sostenible y elemento.</caption>
        <thead>
          <tr className="border-b border-ink">
            <th scope="col" className="folio py-2 pr-4 font-normal text-ink-subtle">ODS</th>
            {items.map((it, i) => (
              <th key={it.id} scope="col" className="py-2 pr-4 font-normal">
                <LayerSwatch index={i} />
                <span className="sr-only">{it.name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {present.map((sdg) => (
            <tr key={sdg} className="border-b border-rule">
              <th scope="row" className="py-2.5 pr-4 font-normal">
                <span className="tabular font-mono text-sm text-ink">{String(sdg).padStart(2, "0")}</span>
                <span className="ml-3 text-sm text-ink-muted">{SDG_NAME[sdg]}</span>
              </th>
              {items.map((it) => {
                const c = it.sdg.find((s) => s.sdg === sdg)?.count ?? 0;
                const d = c ? 4 + 14 * Math.sqrt(c / max) : 0;
                return (
                  <td key={it.id} className="py-2.5 pr-4">
                    <span className="flex items-center gap-2">
                      <span aria-hidden className="grid size-5 place-items-center">
                        {c ? (
                          <span className="rounded-full border border-ink bg-chlorophyll-wash" style={{ width: d, height: d }} />
                        ) : (
                          <span className="h-px w-2 bg-rule" />
                        )}
                      </span>
                      <span className="tabular font-mono text-sm text-ink-muted">{c ? nf.format(c) : "—"}</span>
                    </span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Conclusión con plantilla: quién lidera cada recuento y el aviso de que es volumen, no calidad. */
export function Conclusion({ items, kind }: { items: CompareItem[]; kind: CompareKind }) {
  const keys = kpiKeys(items);
  const leaders = keys.map((k) => {
    const max = Math.max(...items.map((it) => val(it, k)));
    const who = items.filter((it) => val(it, k) === max);
    return { k, who, tie: who.length === items.length };
  });
  const sentences = leaders
    .filter((l) => !l.tie)
    .map((l) => `${l.who.map((w) => w.name).join(" y ")} ${l.who.length > 1 ? "empatan en" : "suma más"} ${KPI_LABEL[l.k].toLowerCase()}`);
  const wins = new Map<string, number>();
  leaders.forEach((l) => !l.tie && l.who.forEach((w) => wins.set(w.id, (wins.get(w.id) ?? 0) + 1)));
  const top = [...wins.entries()].sort((a, b) => b[1] - a[1]);
  const sweep = top.length === 1 && top[0][1] === leaders.filter((l) => !l.tie).length;

  return (
    <div className="max-w-[64ch] space-y-5 text-lg leading-relaxed text-ink">
      <p>
        {sentences.length ? `${sentences.join("; ")}.` : "Los recuentos coinciden en todas las filas."}{" "}
        {sweep &&
          `${items.find((it) => it.id === top[0][0])?.name} es ${kind === "group" ? "el más grande" : "la más grande"} en todo lo que se mide aquí, lo que habla de tamaño, no de encaje contigo.`}
      </p>
      <p className="text-ink-muted">
        Los recuentos miden <em className="font-display">volumen, no calidad</em>: salen de los portales oficiales de
        cada universidad, que no publican con el mismo detalle, y no dicen nada del impacto, la financiación por
        persona ni el ambiente de trabajo. Para elegir {KIND_LABEL[kind].one}, lee sus líneas y habla con quien
        lo dirige.
      </p>
      <Tag tone="oxide">Orientativo · recuentos de portales</Tag>
    </div>
  );
}
