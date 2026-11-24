"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useId, useState } from "react";
import type { ComponentKey } from "@/lib/chat";
import type { AffinityChartData } from "@/lib/report";

const pct = (v: number) => `${Math.round(100 * v)} %`;

/**
 * Relleno de cada variable del ranking con la paleta de lámina: un solo acento (azul de Prusia), tinta y ocre,
 * distinguidos además por trama (lleno, rayado, punteado) para que se lean en blanco y negro y sin color.
 */
const FILL: Record<ComponentKey, { kind: "solid" | "hatch" | "dots"; color: string }> = {
  semantic: { kind: "solid", color: "var(--prussian)" },
  lexical: { kind: "hatch", color: "var(--prussian)" },
  skills: { kind: "solid", color: "var(--ochre)" },
  location: { kind: "hatch", color: "var(--ink)" },
  activity: { kind: "dots", color: "var(--ink)" },
  opportunity_available: { kind: "hatch", color: "var(--ochre)" },
  capability_match: { kind: "dots", color: "var(--ochre)" },
};
/** Variable que el backend añada sin entrada en FILL: contorno vacío en vez de romper el informe. */
const FALLBACK = { kind: "solid", color: "var(--paper)" } as const;
const fillSpec = (k: ComponentKey) => FILL[k] ?? FALLBACK;

/** Definiciones SVG de las tramas; `uid` evita colisiones de id entre láminas. */
function Patterns({ uid }: { uid: string }) {
  return (
    <defs>
      {(Object.keys(FILL) as ComponentKey[]).map((k) => {
        const f = FILL[k];
        if (f.kind === "solid") return null;
        return (
          <pattern key={k} id={`${uid}-${k}`} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform={f.kind === "hatch" ? "rotate(45)" : undefined}>
            {f.kind === "hatch" ? (
              <line x1="0" y1="0" x2="0" y2="5" stroke={f.color} strokeWidth="1.6" />
            ) : (
              <circle cx="2.5" cy="2.5" r="0.95" fill={f.color} />
            )}
          </pattern>
        );
      })}
    </defs>
  );
}

const fillFor = (uid: string, k: ComponentKey) => {
  const f = fillSpec(k);
  return f.kind === "solid" ? f.color : `url(#${uid}-${k})`;
};

/** Muestra de leyenda: un cuadrado con la misma trama que la barra. */
export function Swatch({ k, uid }: { k: ComponentKey; uid: string }) {
  return (
    <svg aria-hidden width="14" height="10" className="shrink-0">
      <Patterns uid={uid} />
      <rect x="0.5" y="0.5" width="13" height="9" fill={fillFor(uid, k)} stroke="var(--ink)" strokeWidth="0.75" />
    </svg>
  );
}

const ROW = 46;
const LEFT = 0;
const WIDTH = 640;
const BAR_H = 14;

/**
 * Lámina «Fig. 1» (SCRUM-87, restilizada en SCRUM-118): una barra por alternativa apilada por la aportación de
 * cada variable del ranking; la longitud total es la afinidad (0–100 %). Retícula fina cada 25 %, cifras en mono y
 * dibujado de izquierda a derecha al entrar (sin animación con prefers-reduced-motion). La vista «Datos» da la
 * misma información en tabla.
 */
export function AffinityChart({ data }: { data: AffinityChartData }) {
  const uid = useId().replace(/:/g, "");
  const reduce = useReducedMotion();
  const [view, setView] = useState<"plate" | "table">("plate");
  const [hover, setHover] = useState<{ n: number; key: ComponentKey } | null>(null);
  if (data.groups.length === 0) return null;
  const height = data.groups.length * ROW + 28;
  const active = hover ? data.groups.find((g) => g.n === hover.n) : undefined;
  const activeComp = hover ? data.components.find((c) => c.key === hover.key) : undefined;

  return (
    <figure className="report-figure border-t border-ink pt-3">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-3">
        <span>
          <span className="folio text-ink-subtle">Fig. 1 · Afinidad</span>
          <span className="mt-1 block font-display text-xl italic [font-variation-settings:'opsz'_36]">
            De dónde sale la afinidad de cada grupo
          </span>
        </span>
        <span role="group" aria-label="Vista de la figura" className="flex gap-4 print:hidden">
          {(["plate", "table"] as const).map((v) => (
            <button
              key={v}
              type="button"
              aria-pressed={view === v}
              onClick={() => setView(v)}
              className={`folio border-b pb-0.5 transition-colors duration-200 ${
                view === v ? "border-prussian text-ink" : "border-transparent text-ink-subtle hover:text-ink"
              }`}
            >
              {v === "plate" ? "Gráfico" : "Datos"}
            </button>
          ))}
        </span>
      </figcaption>

      <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-muted" aria-label="Leyenda">
        {data.components.map((c) => (
          <li key={c.key} className="flex items-center gap-2">
            <Swatch k={c.key} uid={`${uid}l`} />
            {c.label} <span className="tabular font-mono text-xs text-ink-subtle">×{c.weight.toFixed(2)}</span>
          </li>
        ))}
      </ul>

      {view === "table" ? (
        <div className="mt-5 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <caption className="sr-only">Valor de cada variable del ranking y afinidad total por alternativa</caption>
            <thead>
              <tr className="border-b border-ink">
                <th scope="col" className="folio py-2 pr-2 font-normal text-ink-subtle">Grupo</th>
                {data.components.map((c) => (
                  <th key={c.key} scope="col" className="folio px-2 py-2 text-right font-normal text-ink-subtle">
                    {c.label}
                  </th>
                ))}
                <th scope="col" className="folio py-2 pl-2 text-right font-normal text-ink-subtle">Afinidad</th>
              </tr>
            </thead>
            <tbody>
              {data.groups.map((g) => (
                <tr key={g.group_id} className="border-b border-rule">
                  <th scope="row" className="py-2 pr-2 font-normal text-ink">
                    <span className="tabular mr-2 font-mono text-ink-subtle">{String(g.n).padStart(2, "0")}</span>
                    {g.label}
                  </th>
                  {data.components.map((c) => (
                    <td key={c.key} className="tabular px-2 py-2 text-right font-mono text-ink-muted">
                      {g.components[c.key] == null ? "—" : pct(g.components[c.key]!)}
                    </td>
                  ))}
                  <td className="tabular py-2 pl-2 text-right font-mono text-ink">{pct(g.score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="mt-5">
          <svg viewBox={`0 0 ${WIDTH} ${height}`} className="block h-auto w-full overflow-visible" role="group" aria-label="Barras de afinidad por alternativa">
            <Patterns uid={uid} />
            {/* Retícula fina: 0, 25, 50, 75 y 100 % */}
            {[0, 0.25, 0.5, 0.75, 1].map((t) => (
              <g key={t}>
                <line x1={LEFT + t * WIDTH} x2={LEFT + t * WIDTH} y1={0} y2={height - 20} stroke={t === 0 ? "var(--ink)" : "var(--rule)"} strokeWidth={t === 0 ? 1 : 0.75} strokeDasharray={t === 0 ? undefined : "2 3"} />
                <text x={LEFT + t * WIDTH} y={height - 4} textAnchor={t === 0 ? "start" : t === 1 ? "end" : "middle"} className="tabular fill-ink-subtle font-mono" fontSize={11}>
                  {Math.round(t * 100)}
                </text>
              </g>
            ))}
            {data.groups.map((g, gi) => {
              const y = gi * ROW;
              let x = LEFT;
              const label = `${g.n}. ${g.label}: afinidad ${pct(g.score)}. ${data.components
                .map((c) => `${c.label} aporta ${Math.round(100 * (g.contributions[c.key] ?? 0))} puntos`)
                .join(", ")}.`;
              return (
                <g key={g.group_id}>
                  <title>{label}</title>
                  <text x={LEFT + 4} y={y + 12} className="fill-ink" fontSize={13}>
                    <tspan className="tabular fill-ink-subtle font-mono" fontSize={11}>
                      {String(g.n).padStart(2, "0")}{"  "}
                    </tspan>
                    {g.label.length > 70 ? `${g.label.slice(0, 68)}…` : g.label}
                  </text>
                  {data.components.map((c, ci) => {
                    const v = g.contributions[c.key] ?? 0;
                    if (v <= 0) return null;
                    const w = v * WIDTH;
                    const x0 = x;
                    x += w;
                    const dim = hover && !(hover.n === g.n && hover.key === c.key);
                    return (
                      <motion.rect
                        key={c.key}
                        x={x0}
                        y={y + 20}
                        height={BAR_H}
                        fill={fillFor(uid, c.key)}
                        stroke="var(--ink)"
                        strokeWidth={0.6}
                        tabIndex={0}
                        aria-label={`${c.label}: ${pct(g.components[c.key] ?? 0)}, aporta ${Math.round(100 * v)} puntos`}
                        onMouseEnter={() => setHover({ n: g.n, key: c.key })}
                        onMouseLeave={() => setHover(null)}
                        onFocus={() => setHover({ n: g.n, key: c.key })}
                        onBlur={() => setHover(null)}
                        style={{ opacity: dim ? 0.45 : 1, transition: "opacity 200ms var(--ease-ink)" }}
                        {...(reduce
                          ? { width: w }
                          : {
                              initial: { width: 0 },
                              whileInView: { width: w },
                              viewport: { once: true, margin: "-10% 0px" },
                              transition: { delay: 0.15 + gi * 0.12 + ci * 0.18, duration: 0.5, ease: [0.65, 0, 0.35, 1] },
                            })}
                      />
                    );
                  })}
                  <text x={Math.min(LEFT + g.score * WIDTH + 8, WIDTH - 2)} y={y + 31} textAnchor={g.score > 0.9 ? "end" : "start"} className="tabular fill-ink font-mono" fontSize={12}>
                    {pct(g.score)}
                  </text>
                </g>
              );
            })}
          </svg>
          <p className="tabular mt-2 h-5 font-mono text-xs text-ink-muted" aria-live="polite">
            {active && activeComp
              ? `${String(active.n).padStart(2, "0")} · ${activeComp.label}: ${pct(active.components[activeComp.key] ?? 0)} → aporta ${Math.round(
                  100 * (active.contributions[activeComp.key] ?? 0),
                )} de ${Math.round(100 * active.score)} puntos`
              : ""}
          </p>
        </div>
      )}
      <p className="mt-2 max-w-[68ch] text-sm text-ink-subtle">
        Afinidad = media ponderada de las variables del recomendador (pesos {data.weights_version}). Cada tramo mide lo
        que aporta su variable; la longitud total es la afinidad.
      </p>
    </figure>
  );
}

/**
 * Desglose del porqué de un espécimen (SCRUM-118): una fila por variable del ranking con su valor (0–100 %) como
 * regleta fina y su aportación en puntos. Incluye «Actividad» cuando el recomendador la usa.
 */
export function AffinityBreakdown({
  components,
  values,
  contributions,
}: {
  components: AffinityChartData["components"];
  values: Partial<Record<ComponentKey, number | null>>;
  contributions: Partial<Record<ComponentKey, number>>;
}) {
  const uid = useId().replace(/:/g, "");
  const reduce = useReducedMotion();
  return (
    <dl className="space-y-2.5">
      {components.map((c, i) => {
        const v = values[c.key];
        return (
          <div key={c.key} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3 text-sm">
            <dt className="flex items-center gap-2 text-ink-muted">
              <Swatch k={c.key} uid={`${uid}${i}`} />
              <span className="truncate">{c.label}</span>
            </dt>
            <dd className="relative h-2 border-l border-ink" aria-hidden>
              <span className="absolute inset-x-0 top-1/2 border-t border-dashed border-rule" />
              {v != null && (
                <motion.span
                  className="absolute inset-y-0 left-0 bg-ink"
                  style={{ originX: 0, width: `${100 * v}%` }}
                  initial={reduce ? false : { scaleX: 0 }}
                  whileInView={{ scaleX: 1 }}
                  viewport={{ once: true }}
                  transition={{ delay: 0.1 + i * 0.08, duration: 0.5, ease: [0.65, 0, 0.35, 1] }}
                />
              )}
            </dd>
            <dd className="tabular w-24 text-right font-mono text-xs text-ink">
              {v == null ? (
                <span className="text-ink-subtle">no aplica</span>
              ) : (
                <>
                  {pct(v)} <span className="text-ink-subtle">+{Math.round(100 * (contributions[c.key] ?? 0))}</span>
                </>
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
