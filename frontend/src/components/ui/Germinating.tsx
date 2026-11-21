import { cn } from "./cn";

/**
 * Skeleton "germinando": bloques de papel con pulso lento (2.4 s) y un brote mínimo
 * dibujado a tinta. Con prefers-reduced-motion queda estático (globals.css).
 */
export function Germinating({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cn("block rounded-[1px] bg-paper-edge [animation:germinate_2.4s_var(--ease-ink)_infinite]", className)}
    />
  );
}

export const Skeleton = Germinating;

/** Lámina vacía mientras carga, con brote y leyenda accesible. */
export function GerminatingPlate({ label = "Germinando resultados…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="rounded-[var(--radius-plate)] border border-rule bg-paper-deep p-6">
      <span className="sr-only">{label}</span>
      <div className="flex items-start gap-5">
        <svg aria-hidden viewBox="0 0 40 56" className="h-14 w-10 shrink-0 text-ink-subtle" fill="none" stroke="currentColor">
          <path d="M20 54V22" strokeWidth="1" />
          <path d="M20 30c-8-1-12-7-12-13 7 0 12 5 12 13Z" strokeWidth="1" className="[animation:germinate_2.4s_infinite]" />
          <path d="M20 24c6-1 10-6 10-11-6 0-10 4-10 11Z" strokeWidth="1" className="[animation:germinate_2.4s_.6s_infinite]" />
          <path d="M8 54h24" strokeWidth="1" strokeDasharray="2 3" />
        </svg>
        <div className="flex-1 space-y-3 pt-1">
          <Germinating className="h-3 w-24" />
          <Germinating className="h-6 w-4/5" />
          <Germinating className="h-3 w-full" />
          <Germinating className="h-3 w-2/3" />
        </div>
      </div>
    </div>
  );
}
