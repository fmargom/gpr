import type { ReactNode } from "react";
import { cn } from "./cn";

/**
 * Sección numerada editorial: filete superior a tinta, número mono "§ 03",
 * kicker mono y titular serif. Retícula: 12 col (3 para el índice, 9 para el contenido) en ≥ lg.
 */
export function Section({
  number,
  kicker,
  title,
  intro,
  id,
  className,
  children,
}: {
  number: number;
  kicker?: string;
  title: ReactNode;
  intro?: ReactNode;
  id?: string;
  className?: string;
  children?: ReactNode;
}) {
  const headingId = id ? `${id}-titulo` : undefined;
  return (
    <section id={id} aria-labelledby={headingId} className={cn("border-t border-ink pt-6 pb-20 sm:pb-28", className)}>
      <div className="grid gap-6 lg:grid-cols-12 lg:gap-6">
        <div className="flex items-baseline gap-4 lg:col-span-3 lg:flex-col lg:gap-2">
          <span className="tabular font-mono text-sm text-ink">§ {String(number).padStart(2, "0")}</span>
          {kicker && <span className="folio text-ink-subtle">{kicker}</span>}
        </div>
        <div className="lg:col-span-9">
          <h2
            id={headingId}
            className="max-w-[18ch] font-display text-display-sm font-light tracking-[-0.02em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_30]"
          >
            {title}
          </h2>
          {intro && <div className="mt-5 max-w-[60ch] text-lg leading-relaxed text-ink-muted">{intro}</div>}
          {children && <div className="mt-12">{children}</div>}
        </div>
      </div>
    </section>
  );
}
