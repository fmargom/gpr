import type { ComponentProps, ReactNode } from "react";
import { cn } from "./cn";

/** Tarjeta (SCRUM-141): superficie blanca, borde fino, radio 12 px y sombra mínima. */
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
        "relative rounded-[var(--radius-plate)] border border-rule bg-paper p-5 shadow-[var(--shadow-card)] sm:p-6",
        interactive && "transition-[border-color,box-shadow] duration-200 hover:border-rule-strong hover:shadow-[var(--shadow-pop)]",
        className,
      )}
      {...rest}
    >
      {folio && <p className="mb-3 text-xs font-medium text-ink-subtle">{folio}</p>}
      {children}
    </article>
  );
}

export const Card = Plate;
