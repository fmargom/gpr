"use client";

import { motion } from "framer-motion";
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "./cn";

export type TabItem = { id: string; label: string; count?: number; content: ReactNode };

/**
 * Pestañas ARIA (roving tabindex, flechas/Inicio/Fin). El indicador es un filete
 * azul de Prusia que se desliza bajo la pestaña activa (layoutId).
 */
export function Tabs({ items, defaultId, label }: { items: TabItem[]; defaultId?: string; label: string }) {
  const [active, setActive] = useState(defaultId ?? items[0]?.id);
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const uid = useId();

  function onKey(e: KeyboardEvent, i: number) {
    const last = items.length - 1;
    const next =
      e.key === "ArrowRight" ? (i === last ? 0 : i + 1)
      : e.key === "ArrowLeft" ? (i === 0 ? last : i - 1)
      : e.key === "Home" ? 0
      : e.key === "End" ? last
      : -1;
    if (next < 0) return;
    e.preventDefault();
    setActive(items[next].id);
    refs.current[next]?.focus();
  }

  return (
    <div>
      <div role="tablist" aria-label={label} className="flex gap-6 overflow-x-auto border-b border-rule sm:gap-8">
        {items.map((t, i) => {
          const selected = t.id === active;
          return (
            <button
              key={t.id}
              ref={(el) => {
                refs.current[i] = el;
              }}
              role="tab"
              id={`${uid}-tab-${t.id}`}
              aria-selected={selected}
              aria-controls={`${uid}-panel-${t.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setActive(t.id)}
              onKeyDown={(e) => onKey(e, i)}
              className={cn(
                "relative -mb-px flex shrink-0 items-baseline gap-2 pb-3 pt-1 text-sm font-medium transition-colors",
                selected ? "text-ink" : "text-ink-subtle hover:text-ink",
              )}
            >
              {t.label}
              {t.count !== undefined && <span className="tabular rounded-full bg-paper-deep px-1.5 text-xs text-ink-subtle">{t.count}</span>}
              {selected && (
                <motion.span
                  layoutId={`${uid}-ink`}
                  className="absolute inset-x-0 -bottom-px h-0.5 bg-ink"
                  transition={{ type: "spring", stiffness: 420, damping: 38 }}
                />
              )}
            </button>
          );
        })}
      </div>
      {items.map((t) => (
        <div
          key={t.id}
          role="tabpanel"
          id={`${uid}-panel-${t.id}`}
          aria-labelledby={`${uid}-tab-${t.id}`}
          hidden={t.id !== active}
          tabIndex={0}
          className="pt-6 focus-visible:outline-offset-8"
        >
          {t.content}
        </div>
      ))}
    </div>
  );
}
