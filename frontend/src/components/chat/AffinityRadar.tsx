"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import type { ComponentKey, Recommendation } from "@/lib/chat";
import { COMPONENT_LABEL, COMPONENT_LABEL_SHORT } from "@/lib/labels";

const W = 260;
const H = 200;
const CX = W / 2;
const CY = H / 2 + 2;
const R = 64;
const ORDER: ComponentKey[] = ["semantic", "lexical", "skills", "location", "activity", "capability_match"];
const pct = (v: number) => `${Math.round(100 * v)} %`;

function point(i: number, n: number, v: number): [number, number] {
  const a = (2 * Math.PI * i) / n - Math.PI / 2;
  return [CX + R * v * Math.cos(a), CY + R * v * Math.sin(a)];
}

/** Variables del ranking que aplican a esta recomendación (las null no se dibujan), en orden fijo. */
export function applicableAxes(r: Recommendation): { key: ComponentKey; value: number; contribution: number }[] {
  if (!r.components) return [];
  return ORDER.filter((k) => r.components![k] != null).map((k) => ({
    key: k,
    value: r.components![k] ?? 0,
    contribution: r.contributions?.[k] ?? 0,
  }));
}

/**
 * Desglose de la afinidad (SCRUM-47/90) a la manera del herbario: gráfico de araña a tinta con lavado clorofila
 * (si hay ≥ 3 variables) y, al lado, la tabla mono de valor y aportación de cada variable, incluida la
 * actividad investigadora. El radar es decorativo para lectores de pantalla: la tabla lleva los datos.
 */
export function AffinityBreakdown({ rec: r }: { rec: Recommendation }) {
  const axes = applicableAxes(r);
  const [hover, setHover] = useState<ComponentKey | null>(null);
  const reduce = useReducedMotion();
  if (axes.length === 0) return null;
  const n = axes.length;
  const shape = axes.map((a, i) => point(i, n, a.value).join(",")).join(" ");

  return (
    <div className="grid items-center gap-4 sm:grid-cols-[minmax(0,15rem)_1fr]">
      {n >= 3 && (
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-[15rem] overflow-visible" aria-hidden>
          {[0.25, 0.5, 0.75, 1].map((s) => (
            <polygon
              key={s}
              points={axes.map((_, i) => point(i, n, s).join(",")).join(" ")}
              fill="none"
              stroke="var(--rule)"
              strokeWidth={s === 1 ? 0.9 : 0.6}
              strokeDasharray={s === 1 ? undefined : "1 3"}
            />
          ))}
          {axes.map((a, i) => {
            const [x, y] = point(i, n, 1);
            const [lx, ly] = point(i, n, 1.24);
            const on = hover === a.key;
            return (
              <g key={a.key}>
                <line x1={CX} y1={CY} x2={x} y2={y} stroke="var(--rule)" strokeWidth={0.6} />
                <text
                  x={lx}
                  y={ly}
                  textAnchor={Math.abs(lx - CX) < 8 ? "middle" : lx > CX ? "start" : "end"}
                  dominantBaseline="middle"
                  fontFamily="var(--font-mono)"
                  fontSize={9.5}
                  letterSpacing={0.6}
                  fill={on ? "var(--ink)" : "var(--ink-subtle)"}
                >
                  {(COMPONENT_LABEL_SHORT[a.key] ?? a.key).toUpperCase()}
                </text>
              </g>
            );
          })}
          <motion.polygon
            points={shape}
            fill="var(--chlorophyll)"
            fillOpacity={0.16}
            stroke="var(--ink)"
            strokeWidth={1.1}
            strokeLinejoin="round"
            style={{ transformOrigin: `${CX}px ${CY}px` }}
            {...(reduce
              ? {}
              : {
                  initial: { scale: 0.2, opacity: 0 },
                  whileInView: { scale: 1, opacity: 1 },
                  viewport: { once: true },
                  transition: { duration: 0.8, ease: [0.22, 1, 0.36, 1] as const },
                })}
          />
          {axes.map((a, i) => {
            const [x, y] = point(i, n, a.value);
            return <circle key={a.key} cx={x} cy={y} r={hover === a.key ? 3.4 : 2.2} fill="var(--ink)" />;
          })}
        </svg>
      )}
      <table className="w-full text-sm">
        <caption className="sr-only">
          Desglose de la afinidad de {r.group_name}: valor de cada variable y puntos que aporta al total de{" "}
          {pct(r.score)}
        </caption>
        <thead>
          <tr className="border-b border-ink">
            <th scope="col" className="folio py-1.5 pr-3 text-left font-normal text-ink-subtle">
              Variable
            </th>
            <th scope="col" className="folio py-1.5 px-2 text-right font-normal text-ink-subtle">
              Valor
            </th>
            <th scope="col" className="folio py-1.5 pl-2 text-right font-normal text-ink-subtle">
              Aporta
            </th>
          </tr>
        </thead>
        <tbody>
          {axes.map((a) => (
            <tr
              key={a.key}
              onMouseEnter={() => setHover(a.key)}
              onMouseLeave={() => setHover(null)}
              className="border-b border-rule transition-colors duration-200 hover:bg-paper"
            >
              <th scope="row" className="py-1.5 pr-3 text-left font-normal text-ink">
                <span className="block">{COMPONENT_LABEL[a.key] ?? a.key}</span>
                <span aria-hidden className="mt-1 block h-px w-full bg-rule">
                  <span className="block h-px bg-chlorophyll" style={{ width: `${100 * a.value}%` }} />
                </span>
              </th>
              <td className="tabular px-2 py-1.5 text-right font-mono text-[0.8125rem] text-ink">{pct(a.value)}</td>
              <td className="tabular py-1.5 pl-2 text-right font-mono text-[0.8125rem] text-ink-muted">
                {Math.round(100 * a.contribution)} pt
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className="folio pt-2 pr-3 text-left font-normal text-ink-subtle">
              Afinidad
            </th>
            <td />
            <td className="tabular pt-2 pl-2 text-right font-mono text-[0.8125rem] font-medium text-ink">
              {Math.round(100 * r.score)} pt
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
