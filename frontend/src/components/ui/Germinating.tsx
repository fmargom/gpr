import { cn } from "./cn";

/** Skeleton de carga (SCRUM-141). Con prefers-reduced-motion queda estático (globals.css). */
export function Germinating({ className }: { className?: string }) {
  return <span aria-hidden className={cn("block animate-pulse rounded-md bg-paper-edge", className)} />;
}

export const Skeleton = Germinating;

/** Tarjeta de carga con leyenda accesible. */
export function GerminatingPlate({ label = "Cargando resultados…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="rounded-[var(--radius-plate)] border border-rule bg-paper p-5">
      <span className="sr-only">{label}</span>
      <div className="space-y-3">
        <Germinating className="h-3 w-24" />
        <Germinating className="h-5 w-3/4" />
        <Germinating className="h-3 w-full" />
        <Germinating className="h-3 w-2/3" />
      </div>
    </div>
  );
}
