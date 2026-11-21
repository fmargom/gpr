"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import type { TradeoffChartData } from "@/lib/report";

const SIZE = 400;
const C = SIZE / 2;
const R = 120;

function point(i: number, n: number, v: number): [number, number] {
  const a = (2 * Math.PI * i) / n - Math.PI / 2;
  return [C + R * v * Math.cos(a), C + R * v * Math.sin(a)];
}

/**
 * Lámina «Fig. 3» (SCRUM-88, restilizada en SCRUM-118): araña de criterios. El espécimen que se mira va en
 * clorofila (el único acento) y la recomendación principal, como referencia, en tinta discontinua. Retícula fina,
 * cifras en mono y el contorno se dibuja al entrar. La tabla de debajo compara todas las alternativas.
 */
export function TradeoffChart({ data }: { data: TradeoffChartData }) {
  const reduce = useReducedMotion();
  const [selected, setSelected] = useState(data.series.length > 1 ? data.series[1].n : (data.series[0]?.n ?? 0));
  if (data.series.length === 0) return null;
  if (data.criteria.length < 3) return <TradeoffTable data={data} selected={selected} open />;
  const n = data.criteria.length;
  const reference = data.series[0];
  const current = data.series.find((s) => s.n === selected) ?? reference;
  const shape = (s: (typeof data.series)[number]) =>
    data.criteria.map((c, i) => point(i, n, s.values[c.key] ?? 0).join(",")).join(" ");
  const draw = reduce
    ? {}
    : {
        initial: { pathLength: 0, fillOpacity: 0 },
        whileInView: { pathLength: 1, fillOpacity: 0.14 },
        viewport: { once: true },
        transition: { pathLength: { duration: 1.1, ease: [0.65, 0, 0.35, 1] as const }, fillOpacity: { delay: 0.9, duration: 0.5 } },
      };

  return (
    <figure className="report-figure border-t border-ink pt-3">
      <figcaption>
        <span className="folio text-ink-subtle">Fig. 3 · Comparación</span>
        <span className="mt-1 block font-display text-xl italic [font-variation-settings:'opsz'_36]">
          Qué ganas y qué cedes con cada espécimen
        </span>
      </figcaption>
      <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 print:hidden" role="group" aria-label="Espécimen que se compara">
        {data.series.map((s) => (
          <button
            key={s.group_id}
            type="button"
            aria-pressed={s.n === current.n}
            onClick={() => setSelected(s.n)}
            className={`max-w-full truncate border-b pb-0.5 text-left text-sm transition-colors duration-200 ${
              s.n === current.n ? "border-chlorophyll text-ink" : "border-transparent text-ink-muted hover:text-ink"
            }`}
          >
            <span className="tabular mr-1.5 font-mono text-xs text-ink-subtle">{String(s.n).padStart(2, "0")}</span>
            {s.label}
          </button>
        ))}
      </div>

      <div className="mt-6 grid items-center gap-8 md:grid-cols-[minmax(0,26rem)_1fr]">
        <svg
          viewBox={`0 0 ${SIZE} ${SIZE}`}
          className="mx-auto block h-auto w-full max-w-sm overflow-visible"
          role="img"
          aria-label={`Gráfico de araña: ${current.label}${
            current.n !== reference.n ? ` frente a ${reference.label}` : ""
          }. ${data.criteria.map((c) => `${c.label}: ${current.display[c.key]}`).join("; ")}`}
        >
          {[0.25, 0.5, 0.75, 1].map((r) => (
            <polygon
              key={r}
              points={data.criteria.map((_, i) => point(i, n, r).join(",")).join(" ")}
              fill="none"
              stroke={r === 1 ? "var(--ink)" : "var(--rule)"}
              strokeWidth={r === 1 ? 0.9 : 0.75}
              strokeDasharray={r === 1 ? undefined : "2 3"}
            />
          ))}
          {data.criteria.map((c, i) => {
            const [x, y] = point(i, n, 1);
            const [lx, ly] = point(i, n, 1.15);
            return (
              <g key={c.key}>
                <line x1={C} y1={C} x2={x} y2={y} stroke="var(--rule)" strokeWidth={0.75} />
                <text
                  x={lx}
                  y={ly}
                  textAnchor={Math.abs(lx - C) < 8 ? "middle" : lx > C ? "start" : "end"}
                  dominantBaseline="middle"
                  fontSize={11}
                  className="folio fill-ink-muted"
                >
                  {c.label}
                </text>
              </g>
            );
          })}
          {current.n !== reference.n && (
            <polygon points={shape(reference)} fill="none" stroke="var(--ink)" strokeWidth={1} strokeDasharray="4 3" strokeLinejoin="round" />
          )}
          <motion.polygon
            key={current.n}
            points={shape(current)}
            fill="var(--chlorophyll)"
            fillOpacity={0.14}
            stroke="var(--chlorophyll)"
            strokeWidth={1.6}
            strokeLinejoin="round"
            {...draw}
          />
          {data.criteria.map((c, i) => {
            const v = current.values[c.key];
            if (v == null) return null;
            const [x, y] = point(i, n, v);
            return <circle key={c.key} cx={x} cy={y} r={2.6} fill="var(--paper)" stroke="var(--chlorophyll)" strokeWidth={1.4} />;
          })}
        </svg>
        <div>
          <ul className="flex flex-col gap-1.5 text-sm text-ink-muted" aria-label="Leyenda">
            <li className="flex items-center gap-2">
              <span aria-hidden className="w-6 border-t-2 border-chlorophyll" />
              {current.label}
            </li>
            {current.n !== reference.n && (
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-6 border-t border-dashed border-ink" />
                {reference.label} <span className="folio text-ink-subtle">referencia</span>
              </li>
            )}
          </ul>
          <dl className="mt-5">
            {data.criteria.map((c) => (
              <div key={c.key} className="flex items-baseline justify-between gap-3 border-t border-rule py-2" title={c.description}>
                <dt className="text-sm text-ink-muted">{c.label}</dt>
                <dd className="tabular text-right font-mono text-sm text-ink">{current.display[c.key]}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <TradeoffTable data={data} selected={current.n} />
      <p className="mt-3 max-w-[68ch] text-sm text-ink-subtle">
        Cada eje va de 0 (centro) a 1 (borde) y se calcula con los datos que publica cada universidad; «sin datos»
        significa que la fuente no lo publica. Ningún espécimen gana en todo.
      </p>
    </figure>
  );
}

function TradeoffTable({ data, selected, open }: { data: TradeoffChartData; selected: number; open?: boolean }) {
  return (
    <details className="report-details mt-6 text-sm" open={open}>
      <summary className="folio cursor-pointer select-none text-ink-muted hover:text-ink">
        Tabla comparativa de todos los especímenes
      </summary>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[36rem] text-left">
          <thead>
            <tr className="border-b border-ink">
              <th scope="col" className="folio py-2 pr-2 font-normal text-ink-subtle">Espécimen</th>
              {data.criteria.map((c) => (
                <th key={c.key} scope="col" className="folio px-2 py-2 font-normal text-ink-subtle" title={c.description}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.series.map((s) => (
              <tr key={s.group_id} className={`border-b border-rule ${s.n === selected ? "bg-paper-deep" : ""}`}>
                <th scope="row" className="py-2 pr-2 font-normal text-ink">
                  <span className="tabular mr-2 font-mono text-ink-subtle">{String(s.n).padStart(2, "0")}</span>
                  {s.label}
                </th>
                {data.criteria.map((c) => {
                  const v = s.values[c.key];
                  const best = v != null && v > 0 && v === Math.max(...data.series.map((x) => x.values[c.key] ?? -1));
                  return (
                    <td key={c.key} className={`tabular px-2 py-2 font-mono ${best ? "text-chlorophyll" : "text-ink-muted"}`}>
                      {v == null ? "sin datos" : s.display[c.key]}
                      {best && <span className="sr-only"> (el mejor)</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
