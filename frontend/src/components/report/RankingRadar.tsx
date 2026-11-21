"use client";

import { useState } from "react";
import { COMPARE_COLOR, COMPONENT_LABEL_SHORT } from "@/lib/labels";
import type { AffinityChartData } from "@/lib/report";

const W = 280;
const H = 200;
const CX = W / 2;
const CY = H / 2;
const R = 62;
/** Un radar necesita al menos tres ejes: con dos variables aplicables sería una línea. */
export const RADAR_MIN_AXES = 3;

type Group = AffinityChartData["groups"][number];

const pct = (v: number) => `${Math.round(100 * v)} %`;

function point(i: number, n: number, v: number): [number, number] {
  const a = (2 * Math.PI * i) / n - Math.PI / 2;
  return [CX + R * v * Math.cos(a), CY + R * v * Math.sin(a)];
}

/**
 * Gráfico de araña con los criterios del ranking (SCRUM-90): un radar pequeño por alternativa, todos con los
 * mismos ejes (las variables del recomendador que aplican al perfil, de 0 a 100 %). En cada uno se dibuja,
 * en discontinuo, la recomendación principal como referencia. Se usan radares separados en vez de superponer
 * las cinco alternativas porque cinco colores solapados no se distinguen bien (tampoco con daltonismo).
 */
export function RankingRadar({ data }: { data: AffinityChartData }) {
  const axes = data.components;
  if (axes.length < RADAR_MIN_AXES || data.groups.length === 0) return null;
  const reference = data.groups[0];
  return (
    <div className="mt-3">
      {data.groups.length > 1 && (
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Leyenda">
          <li className="flex items-center gap-1.5">
            <span aria-hidden className="h-0.5 w-5" style={{ background: COMPARE_COLOR.selected }} />
            La alternativa de cada gráfico
          </li>
          <li className="flex items-center gap-1.5">
            <span
              aria-hidden
              className="w-5 border-t-2 border-dashed"
              style={{ borderColor: COMPARE_COLOR.reference }}
            />
            {reference.n}. {reference.label} (recomendación principal)
          </li>
        </ul>
      )}
      <ol className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.groups.map((g) => (
          <li key={g.group_id} className="min-w-0">
            <MiniRadar group={g} reference={g.n === reference.n ? null : reference} axes={axes} />
          </li>
        ))}
      </ol>
    </div>
  );
}

function MiniRadar({
  group: g,
  reference,
  axes,
}: {
  group: Group;
  reference: Group | null;
  axes: AffinityChartData["components"];
}) {
  const [hover, setHover] = useState<string | null>(null);
  const n = axes.length;
  const shape = (x: Group) => axes.map((c, i) => point(i, n, x.components[c.key] ?? 0).join(",")).join(" ");
  const active = axes.find((c) => c.key === hover);

  return (
    <div className="h-full rounded-lg border border-line p-3">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="min-w-0 truncate text-ink" title={g.label}>
          <span className="mr-1.5 inline-grid size-5 place-items-center rounded-full bg-ink text-xs font-semibold text-white">
            {g.n}
          </span>
          {g.label} <span className="text-subtle">· {g.university_code}</span>
        </span>
        <span className="shrink-0 font-semibold tabular-nums text-ink">{pct(g.score)}</span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="mx-auto mt-1 w-full max-w-[19rem]"
        role="img"
        aria-label={`${g.label}: ${axes.map((c) => `${c.label} ${pct(g.components[c.key] ?? 0)}`).join(", ")}${
          reference ? `. Referencia: ${reference.label}` : " (recomendación principal)"
        }`}
      >
        {[0.25, 0.5, 0.75, 1].map((r) => (
          <polygon
            key={r}
            points={axes.map((_, i) => point(i, n, r).join(",")).join(" ")}
            fill="none"
            stroke="#e2e8f0"
            strokeWidth={1}
          />
        ))}
        {axes.map((c, i) => {
          const [x, y] = point(i, n, 1);
          const [lx, ly] = point(i, n, 1.2);
          return (
            <g key={c.key}>
              <line x1={CX} y1={CY} x2={x} y2={y} stroke="#e2e8f0" strokeWidth={1} />
              <text
                x={lx}
                y={ly}
                textAnchor={Math.abs(lx - CX) < 8 ? "middle" : lx > CX ? "start" : "end"}
                dominantBaseline="middle"
                fontSize={11}
                fontWeight={hover === c.key ? 600 : 400}
                fill={hover === c.key ? "#0f172a" : "#475569"}
              >
                <title>{c.label}</title>
                {COMPONENT_LABEL_SHORT[c.key] ?? c.label}
              </text>
            </g>
          );
        })}
        {reference && (
          <polygon
            points={shape(reference)}
            fill="none"
            stroke={COMPARE_COLOR.reference}
            strokeWidth={2}
            strokeDasharray="5 4"
            strokeLinejoin="round"
          />
        )}
        <polygon
          points={shape(g)}
          fill={COMPARE_COLOR.selected}
          fillOpacity={0.15}
          stroke={COMPARE_COLOR.selected}
          strokeWidth={2}
          strokeLinejoin="round"
        />
        {axes.map((c, i) => {
          const [x, y] = point(i, n, g.components[c.key] ?? 0);
          return (
            <g
              key={c.key}
              tabIndex={0}
              className="outline-none"
              onMouseEnter={() => setHover(c.key)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(c.key)}
              onBlur={() => setHover(null)}
            >
              {/* Zona de contacto mayor que el marcador */}
              <circle cx={x} cy={y} r={12} fill="transparent" />
              <circle
                cx={x}
                cy={y}
                r={hover === c.key ? 5.5 : 4}
                fill={COMPARE_COLOR.selected}
                stroke="#fff"
                strokeWidth={2}
              />
            </g>
          );
        })}
      </svg>
      <p className="min-h-8 text-center text-xs text-muted" aria-live="polite">
        {active ? (
          <>
            <span className="font-medium text-ink">
              {active.label}: {pct(g.components[active.key] ?? 0)}
            </span>
            {reference && ` · principal: ${pct(reference.components[active.key] ?? 0)}`}
            <br />
            aporta {Math.round(100 * (g.contributions[active.key] ?? 0))} de {Math.round(100 * g.score)} puntos (peso{" "}
            {pct(active.weight)})
          </>
        ) : (
          !reference && "Recomendación principal"
        )}
      </p>
    </div>
  );
}
