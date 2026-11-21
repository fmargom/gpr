import type { ComponentProps, ReactNode } from "react";
import { cn } from "./cn";

/**
 * Lámina (Plate): la "tarjeta" del herbario. Papel algo más hondo, filete fino,
 * esquinas casi rectas, cuatro marcas de registro en las esquinas y un folio mono.
 * Nunca sombra difusa: la profundidad es una línea, no un blur.
 */
export function Plate({
  folio,
  interactive,
  className,
  children,
  ...rest
}: { folio?: ReactNode; interactive?: boolean; children: ReactNode } & ComponentProps<"article">) {
  return (
    <article
      className={cn(
        "group/plate relative rounded-[var(--radius-plate)] border border-rule bg-paper-deep p-5 sm:p-6",
        interactive &&
          "transition-[border-color,transform] duration-300 ease-[var(--ease-leaf)] hover:-translate-y-0.5 hover:border-ink focus-within:border-ink",
        className,
      )}
      {...rest}
    >
      <RegistrationMarks />
      {folio && <p className="folio mb-4 text-ink-subtle">{folio}</p>}
      {children}
    </article>
  );
}

function RegistrationMarks() {
  const mark = "pointer-events-none absolute size-2.5 border-ink-subtle/70";
  return (
    <span aria-hidden>
      <span className={cn(mark, "-left-px -top-px border-l border-t")} />
      <span className={cn(mark, "-right-px -top-px border-r border-t")} />
      <span className={cn(mark, "-bottom-px -left-px border-b border-l")} />
      <span className={cn(mark, "-bottom-px -right-px border-b border-r")} />
    </span>
  );
}

/** Alias semántico para quien busque "Card". */
export const Card = Plate;
