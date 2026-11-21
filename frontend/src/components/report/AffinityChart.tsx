"use client";

import { useState } from "react";
import { COMPONENT_COLOR } from "@/lib/labels";
import type { AffinityChartData } from "@/lib/report";
import { RADAR_MIN_AXES, RankingRadar } from "./RankingRadar";

type View = "bars" | "radar" | "table";

const pct = (v: number) => `${Math.round(100 * v)} %`;

/**
 * Afinidad por grupo (SCRUM-87): una barra horizontal por alternativa, apilada por la aportación de cada
 * variable del ranking. La longitud total es el score (0–100 %). Al pasar por un tramo se ve el valor de la
 * variable y cuánto aporta. La vista «Araña» (SCRUM-90) compara las alternativas variable a variable y «Datos»
 * muestra la misma información en una tabla.
 */
export function AffinityChart({ data }: { data: AffinityChartData }) {
  const [hover, setHover] = useState<{ n: number; key: string } | null>(null);
  const [view, setView] = useState<View>("bars");
  if (data.groups.length === 0) return null;
  const views: { id: View; label: string }[] = [
    { id: "bars", label: "Barras" },
    // Con menos de tres variables aplicables (perfil sin skills ni ubicación) no hay radar que dibujar.
    ...(data.components.length >= RADAR_MIN_AXES ? [{ id: "radar" as const, label: "Araña" }] : []),
    { id: "table", label: "Datos" },
  ];
  return (
    <figure className="rounded-xl border border-line bg-white p-4">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-medium text-ink">Afinidad de cada alternativa y de dónde sale</span>
        <span className="flex gap-1 print:hidden" role="group" aria-label="Vista de la gráfica">
          {views.map((v) => (
            <button
              key={v.id}
              type="button"
              aria-pressed={view === v.id}
              onClick={() => setView(v.id)}
              className={`rounded-full border px-3 py-0.5 text-sm ${
                view === v.id ? "border-ink bg-ink text-white" : "border-line text-muted hover:border-ink"
              }`}
            >
              {v.label}
            </button>
          ))}
        </span>
      </figcaption>
      {view !== "radar" && (
        <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Leyenda">
          {data.components.map((c) => (
            <li key={c.key} className="flex items-center gap-1.5">
              <span aria-hidden className="size-2.5 rounded-sm" style={{ background: COMPONENT_COLOR[c.key] }} />
              {c.label} <span className="text-subtle">(peso {pct(c.weight)})</span>
            </li>
          ))}
        </ul>
      )}

      {view === "radar" ? (
        <RankingRadar data={data} />
      ) : view === "table" ? (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <thead className="text-xs text-subtle">
              <tr>
                <th className="py-1 pr-2 font-medium">Alternativa</th>
                {data.components.map((c) => (
                  <th key={c.key} className="px-2 py-1 text-right font-medium">
                    {c.label}
                  </th>
                ))}
                <th className="py-1 pl-2 text-right font-medium">Afinidad</th>
              </tr>
            </thead>
            <tbody>
              {data.groups.map((g) => (
                <tr key={g.group_id} className="border-t border-line">
                  <td className="py-1.5 pr-2 text-ink">
                    {g.n}. {g.label} <span className="text-subtle">({g.university_code})</span>
                  </td>
                  {data.components.map((c) => (
                    <td key={c.key} className="px-2 py-1.5 text-right tabular-nums text-muted">
                      {g.components[c.key] == null ? "—" : pct(g.components[c.key]!)}
                    </td>
                  ))}
                  <td className="py-1.5 pl-2 text-right font-medium tabular-nums text-ink">{pct(g.score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <ol className="mt-4 space-y-3">
          {data.groups.map((g) => {
            const active = hover?.n === g.n ? data.components.find((c) => c.key === hover.key) : undefined;
            return (
              <li key={g.group_id}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 truncate text-ink" title={g.label}>
                    <span className="mr-1.5 inline-grid size-5 place-items-center rounded-full bg-ink text-xs font-semibold text-white">
                      {g.n}
                    </span>
                    {g.label} <span className="text-subtle">· {g.university_code}</span>
                  </span>
                  <span className="shrink-0 font-semibold tabular-nums text-ink">{pct(g.score)}</span>
                </div>
                <div
                  className="mt-1 flex h-4 gap-0.5 rounded bg-surface"
                  role="img"
                  aria-label={`${g.label}: afinidad ${pct(g.score)}. ${data.components
                    .map((c) => `${c.label} aporta ${Math.round(100 * (g.contributions[c.key] ?? 0))} puntos`)
                    .join(", ")}`}
                >
                  {data.components.map((c, i) => {
                    const v = g.contributions[c.key] ?? 0;
                    if (v <= 0) return null;
                    return (
                      <span
                        key={c.key}
                        onMouseEnter={() => setHover({ n: g.n, key: c.key })}
                        onMouseLeave={() => setHover(null)}
                        onFocus={() => setHover({ n: g.n, key: c.key })}
                        onBlur={() => setHover(null)}
                        tabIndex={0}
                        className={`h-full outline-offset-2 transition-opacity ${i === 0 ? "rounded-l" : ""} ${
                          hover && !(hover.n === g.n && hover.key === c.key) ? "opacity-60" : ""
                        }`}
                        style={{ width: `${100 * v}%`, background: COMPONENT_COLOR[c.key] }}
                      />
                    );
                  })}
                </div>
                <p className="mt-1 h-4 text-xs text-muted" aria-live="polite">
                  {active &&
                    `${active.label}: ${pct(g.components[active.key] ?? 0)} · aporta ${Math.round(
                      100 * (g.contributions[active.key] ?? 0),
                    )} de ${Math.round(100 * g.score)} puntos`}
                </p>
              </li>
            );
          })}
        </ol>
      )}
      <p className="mt-2 text-xs text-subtle">
        Afinidad = media ponderada de las variables del recomendador (versión de pesos {data.weights_version}).{" "}
        {view === "radar"
          ? "Cada eje es una variable y va de 0 (centro) a 100 % (borde); cuanto mayor es el área, mejor encaja."
          : "La longitud de cada color es lo que aporta esa variable."}
      </p>
    </figure>
  );
}
