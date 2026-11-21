"use client";

import { useState } from "react";
import { COMPARE_COLOR } from "@/lib/labels";
import type { TradeoffChartData } from "@/lib/report";

const SIZE = 380;
const C = SIZE / 2;
const R = 105;
const SELECTED = COMPARE_COLOR.selected;
const REFERENCE = COMPARE_COLOR.reference;

function point(i: number, n: number, v: number): [number, number] {
  const a = (2 * Math.PI * i) / n - Math.PI / 2;
  return [C + R * v * Math.cos(a), C + R * v * Math.sin(a)];
}

/**
 * Trade-off entre alternativas (SCRUM-88): gráfico de araña con los criterios del informe. Se compara la
 * alternativa elegida con la recomendación principal (dos series como máximo, para que se lea), y la tabla de
 * debajo muestra todas las alternativas a la vez. Ninguna gana en todos los criterios.
 */
export function TradeoffChart({ data }: { data: TradeoffChartData }) {
  const [selected, setSelected] = useState(data.series.length > 1 ? data.series[1].n : (data.series[0]?.n ?? 0));
  if (data.series.length === 0 || data.criteria.length < 3) return <TradeoffTable data={data} selected={selected} />;
  const n = data.criteria.length;
  const reference = data.series[0];
  const current = data.series.find((s) => s.n === selected) ?? reference;
  const shape = (s: (typeof data.series)[number]) =>
    data.criteria.map((c, i) => point(i, n, s.values[c.key] ?? 0).join(",")).join(" ");

  return (
    <figure className="rounded-xl border border-line bg-white p-4">
      <figcaption className="font-medium text-ink">Qué ganas y qué cedes con cada alternativa</figcaption>
      <div className="mt-2 flex flex-wrap gap-1.5" role="group" aria-label="Alternativa que se compara">
        {data.series.map((s) => (
          <button
            key={s.group_id}
            type="button"
            aria-pressed={s.n === current.n}
            onClick={() => setSelected(s.n)}
            className={`max-w-full truncate rounded-full border px-3 py-1 text-sm ${
              s.n === current.n ? "border-ink bg-ink text-white" : "border-line text-muted hover:border-ink"
            }`}
          >
            {s.n}. {s.label}
          </button>
        ))}
      </div>

      <div className="mt-3 grid items-center gap-4 md:grid-cols-[minmax(0,24rem)_1fr]">
        <svg
          viewBox={`0 0 ${SIZE} ${SIZE}`}
          className="mx-auto w-full max-w-sm"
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
              stroke="#e2e8f0"
              strokeWidth={1}
            />
          ))}
          {data.criteria.map((c, i) => {
            const [x, y] = point(i, n, 1);
            const [lx, ly] = point(i, n, 1.16);
            return (
              <g key={c.key}>
                <line x1={C} y1={C} x2={x} y2={y} stroke="#e2e8f0" strokeWidth={1} />
                <text
                  x={lx}
                  y={ly}
                  textAnchor={Math.abs(lx - C) < 8 ? "middle" : lx > C ? "start" : "end"}
                  dominantBaseline="middle"
                  fontSize={10}
                  fill="#475569"
                >
                  <title>{c.description}</title>
                  {c.label}
                </text>
              </g>
            );
          })}
          {current.n !== reference.n && (
            <polygon
              points={shape(reference)}
              fill="none"
              stroke={REFERENCE}
              strokeWidth={2}
              strokeDasharray="5 4"
              strokeLinejoin="round"
            />
          )}
          <polygon
            points={shape(current)}
            fill={SELECTED}
            fillOpacity={0.15}
            stroke={SELECTED}
            strokeWidth={2}
            strokeLinejoin="round"
          />
          {data.criteria.map((c, i) => {
            const v = current.values[c.key];
            if (v == null) return null;
            const [x, y] = point(i, n, v);
            return (
              <circle key={c.key} cx={x} cy={y} r={4} fill={SELECTED} stroke="#fff" strokeWidth={2}>
                <title>{`${c.label}: ${current.display[c.key]}`}</title>
              </circle>
            );
          })}
        </svg>
        <div className="text-sm">
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Leyenda">
            <li className="flex items-center gap-1.5">
              <span aria-hidden className="h-0.5 w-5" style={{ background: SELECTED }} />
              {current.n}. {current.label}
            </li>
            {current.n !== reference.n && (
              <li className="flex items-center gap-1.5">
                <span aria-hidden className="w-5 border-t-2 border-dashed" style={{ borderColor: REFERENCE }} />
                {reference.n}. {reference.label} (recomendación principal)
              </li>
            )}
          </ul>
          <dl className="mt-3 space-y-1">
            {data.criteria.map((c) => (
              <div key={c.key} className="flex justify-between gap-3 border-t border-line pt-1" title={c.description}>
                <dt className="text-muted">{c.label}</dt>
                <dd className="text-right text-ink">{current.display[c.key]}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <TradeoffTable data={data} selected={current.n} />
      <p className="mt-2 text-xs text-subtle">
        Cada eje va de 0 (centro) a 1 (borde). Los criterios se calculan con los datos publicados por cada universidad;
        «sin datos» significa que la fuente no lo publica.
      </p>
    </figure>
  );
}

function TradeoffTable({ data, selected }: { data: TradeoffChartData; selected: number }) {
  if (data.series.length === 0) return null;
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer select-none text-brand">Comparar todas las alternativas en una tabla</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-[36rem] text-left">
          <thead className="text-xs text-subtle">
            <tr>
              <th className="py-1 pr-2 font-medium">Alternativa</th>
              {data.criteria.map((c) => (
                <th key={c.key} className="px-2 py-1 font-medium" title={c.description}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.series.map((s) => (
              <tr key={s.group_id} className={`border-t border-line ${s.n === selected ? "bg-surface" : ""}`}>
                <td className="py-1.5 pr-2 text-ink">
                  {s.n}. {s.label}
                </td>
                {data.criteria.map((c) => {
                  const v = s.values[c.key];
                  const best = v != null && v === Math.max(...data.series.map((x) => x.values[c.key] ?? -1)) && v > 0;
                  return (
                    <td key={c.key} className={`px-2 py-1.5 ${best ? "font-semibold text-ink" : "text-muted"}`}>
                      {v == null ? "sin datos" : s.display[c.key]}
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
