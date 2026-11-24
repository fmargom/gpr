import type { ReactNode } from "react";
import { cn } from "./cn";

/** Sección de página (SCRUM-141): título, entradilla y contenido. `number` se acepta por compatibilidad. */
export function Section({
  kicker,
  title,
  intro,
  id,
  className,
  children,
}: {
  number?: number;
  kicker?: string;
  title: ReactNode;
  intro?: ReactNode;
  id?: string;
  className?: string;
  children?: ReactNode;
}) {
  const headingId = id ? `${id}-titulo` : undefined;
  return (
    <section id={id} aria-labelledby={headingId} className={cn("py-10 sm:py-14", className)}>
      {kicker && <p className="text-sm font-medium text-prussian">{kicker}</p>}
      <h2 id={headingId} className="mt-1 max-w-[30ch] text-2xl font-semibold tracking-tight text-balance sm:text-[1.75rem]">
        {title}
      </h2>
      {intro && <div className="mt-3 max-w-[65ch] text-[0.9375rem] leading-relaxed text-ink-muted">{intro}</div>}
      {children && <div className="mt-8">{children}</div>}
    </section>
  );
}
