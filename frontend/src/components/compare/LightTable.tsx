"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import { cn, Specimen, describeSpecimen, type SpecimenData } from "@/components/ui";
import type { CompareItem } from "@/types/domain";
import { LAYERS } from "./api";

type Mode = "overlay" | "aligned";

export function toSpecimen(item: CompareItem): SpecimenData {
  return {
    id: item.id,
    lines: item.kpis.lines,
    researchers: item.kpis.researchers,
    publications: item.kpis.publications,
    sdg: item.sdg[0]?.sdg ?? null,
    active: true,
  };
}

/**
 * Mesa de luz: los especímenes se montan sobre el mismo papel, alineados por el suelo. Cada capa se
 * imprime translúcida y en multiplicación (pantalla en modo lámpara), así que lo que coincide se oscurece
 * y lo que difiere queda como un trazo fantasma. Cada capa se puede encender o apagar.
 */
export function LightTable({ items }: { items: CompareItem[] }) {
  const reduce = useReducedMotion();
  const [mode, setMode] = useState<Mode>("overlay");
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const visible = items.filter((it) => !hidden.has(it.id));
  const alpha = visible.length > 1 ? Math.max(0.45, 1 / Math.sqrt(visible.length)) : 1;

  const toggle = (id: string) =>
    setHidden((h) => {
      const n = new Set(h);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  const fade = reduce
    ? {}
    : {
        initial: { opacity: 0, y: 14 },
        exit: { opacity: 0, y: -8, transition: { duration: 0.25 } },
        transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] as const },
      };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <fieldset className="flex flex-wrap gap-2">
          <legend className="sr-only">Capas visibles</legend>
          {items.map((it, i) => {
            const on = !hidden.has(it.id);
            return (
              <button
                key={it.id}
                type="button"
                aria-pressed={on}
                onClick={() => toggle(it.id)}
                className={cn(
                  "inline-flex h-9 items-center gap-2 border px-3 text-sm transition-colors duration-200 ease-[var(--ease-ink)]",
                  on ? "border-ink text-ink" : "border-rule text-ink-subtle line-through",
                )}
              >
                <LayerSwatch index={i} />
                <span className="max-w-[22ch] truncate">{it.name}</span>
              </button>
            );
          })}
        </fieldset>
        <div role="group" aria-label="Disposición" className="flex border border-ink">
          {(["overlay", "aligned"] as const).map((m) => (
            <button
              key={m}
              type="button"
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
              className={cn(
                "folio h-9 px-3 transition-colors duration-200",
                mode === m ? "bg-ink text-paper" : "text-ink hover:bg-paper-deep",
              )}
            >
              {m === "overlay" ? "Superponer" : "Alinear"}
            </button>
          ))}
        </div>
      </div>

      <div className="relative mt-6 border border-rule bg-paper-deep">
        {/* Retícula de la mesa: filetes cada 10 % para leer alturas */}
        <div aria-hidden className="pointer-events-none absolute inset-0 grid grid-cols-10">
          {Array.from({ length: 10 }, (_, i) => (
            <span key={i} className="border-r border-rule/50 last:border-r-0" />
          ))}
        </div>

        {mode === "overlay" ? (
          <div className="relative mx-auto aspect-[240/340] w-full max-w-sm">
            <AnimatePresence>
              {visible.map((it) => {
                const i = items.indexOf(it);
                return (
                  <motion.div
                    key={it.id}
                    {...fade}
                    animate={{ opacity: alpha, y: 0 }}
                    className="absolute inset-0 mix-blend-multiply dark:mix-blend-screen"
                  >
                    <Specimen data={toSpecimen(it)} animate={false} title={`Capa ${LAYERS[i].mark}: ${it.name}. ${describeSpecimen(toSpecimen(it))}`} />
                  </motion.div>
                );
              })}
            </AnimatePresence>
            {visible.length === 0 && (
              <p className="absolute inset-0 grid place-items-center text-sm text-ink-muted">Todas las capas están apagadas.</p>
            )}
          </div>
        ) : (
          <motion.ul layout={!reduce} className="relative grid grid-cols-2 gap-px sm:grid-cols-4">
            <AnimatePresence>
              {visible.map((it) => {
                const i = items.indexOf(it);
                return (
                  <motion.li key={it.id} layout={!reduce} {...fade} animate={{ opacity: 1, y: 0 }} className="p-4">
                    <Specimen data={toSpecimen(it)} figure={LAYERS[i].mark} annotated animate={!reduce} />
                    <p className="mt-2 flex items-center gap-2 text-sm text-ink">
                      <LayerSwatch index={i} />
                      <span className="truncate">{it.name}</span>
                    </p>
                  </motion.li>
                );
              })}
            </AnimatePresence>
          </motion.ul>
        )}
      </div>
      <p className="folio mt-3 text-ink-subtle">
        Hojas = líneas · raíces = investigadores · anillos = publicaciones · lavado = ODS dominante. Lo que se oscurece
        al superponer, lo comparten.
      </p>
    </div>
  );
}

/** Muestra de la capa: número romano + trazo con su patrón (no depende solo del color). */
export function LayerSwatch({ index }: { index: number }) {
  const l = LAYERS[index];
  return (
    <span className="inline-flex items-center gap-1.5" aria-hidden>
      <svg viewBox="0 0 20 4" className="h-1 w-5">
        <path d="M0 2h20" stroke={l.color} strokeWidth={2} strokeDasharray={l.dash} />
      </svg>
      <span className="folio text-ink-subtle">{l.mark}</span>
    </span>
  );
}
