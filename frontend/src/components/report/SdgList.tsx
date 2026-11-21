"use client";

import { motion, useReducedMotion } from "framer-motion";
import type { SdgChartData } from "@/lib/report";

/**
 * Lámina «Fig. 4» (SCRUM-92, restilizada en SCRUM-118): ODS a los que se vinculan las líneas de las
 * alternativas. Regleta a tinta por objetivo (nº de líneas) y los números de espécimen en mono.
 */
export function SdgList({ data }: { data: SdgChartData }) {
  const reduce = useReducedMotion();
  if (data.goals.length === 0) return null;
  const max = Math.max(...data.goals.map((g) => g.groups.reduce((a, x) => a + x.lines, 0)));
  return (
    <figure className="report-figure border-t border-ink pt-3">
      <figcaption>
        <span className="folio text-ink-subtle">Fig. 4 · Impacto</span>
        <span className="mt-1 block font-display text-xl italic [font-variation-settings:'opsz'_36]">
          Objetivos de Desarrollo Sostenible que tocan
        </span>
      </figcaption>
      <ul className="mt-4">
        {data.goals.map((g, i) => {
          const total = g.groups.reduce((a, x) => a + x.lines, 0);
          return (
            <li key={g.sdg} className="grid grid-cols-1 gap-x-4 gap-y-1 border-t border-rule py-2.5 sm:grid-cols-[minmax(0,16rem)_1fr_auto] sm:items-center">
              <span className="text-sm text-ink">
                <span className="tabular mr-2 inline-block w-12 font-mono text-xs text-ink-subtle">ODS {String(g.sdg).padStart(2, "0")}</span>
                {g.name}
              </span>
              <span className="relative h-2 border-l border-ink" aria-hidden>
                <motion.span
                  className="absolute inset-y-0 left-0 bg-chlorophyll"
                  style={{ originX: 0, width: `${Math.max(3, (100 * total) / max)}%` }}
                  initial={reduce ? false : { scaleX: 0 }}
                  whileInView={{ scaleX: 1 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.06, duration: 0.5, ease: [0.65, 0, 0.35, 1] }}
                />
              </span>
              <span className="tabular font-mono text-xs text-ink-muted">
                {total} {total === 1 ? "línea" : "líneas"} · nº {g.groups.map((x) => String(x.n).padStart(2, "0")).join(", ")}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 max-w-[68ch] text-sm text-ink-subtle">
        Clasificación automática por similitud de texto con la descripción de cada ODS; es orientativa y las líneas sin
        un ODS claro no se etiquetan.
      </p>
    </figure>
  );
}
