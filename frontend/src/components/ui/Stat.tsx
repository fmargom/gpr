import { cn } from "./cn";

const nf = new Intl.NumberFormat("es-ES");

/**
 * Cifra de herbario: número mono tabular grande + leyenda mono pequeña + nota opcional.
 * Las cifras SIEMPRE en mono tabular, nunca en serif.
 */
export function Stat({
  value,
  label,
  note,
  size = "md",
  className,
}: {
  value: number | string;
  label: string;
  note?: string;
  size?: "md" | "lg";
  className?: string;
}) {
  const shown = typeof value === "number" ? nf.format(value) : value;
  return (
    <div className={cn("rounded-[var(--radius-plate)] border border-rule bg-paper p-4 shadow-[var(--shadow-card)]", className)}>
      <dt className="text-sm text-ink-subtle">{label}</dt>
      <dd
        className={cn(
          "tabular mt-2 font-semibold leading-none tracking-tight text-ink",
          size === "lg" ? "text-4xl" : "text-2xl sm:text-3xl",
        )}
      >
        {shown}
      </dd>
      {note && <dd className="mt-2 text-sm text-ink-muted">{note}</dd>}
    </div>
  );
}

/** Contenedor semántico para varias Stat. */
export function StatRow({ className, children }: { className?: string; children: React.ReactNode }) {
  return <dl className={cn("grid grid-cols-2 gap-3 sm:grid-cols-4", className)}>{children}</dl>;
}
