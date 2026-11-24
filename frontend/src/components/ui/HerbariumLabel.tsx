import { ExternalLink } from "lucide-react";
import { cn } from "./cn";

const fmt = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Madrid" });

/**
 * Ficha de procedencia (SCRUM-141): universidad, área, fecha de actualización y fuente oficial.
 * Mantiene el nombre del componente por compatibilidad.
 */
export function HerbariumLabel({
  name,
  university,
  area,
  retrievedAt,
  sourceUrl,
  sourceLabel = "Portal oficial",
  className,
}: {
  code?: string;
  name: string;
  university: string;
  area?: string;
  retrievedAt?: string | Date | null;
  sourceUrl: string;
  sourceLabel?: string;
  className?: string;
}) {
  const date = retrievedAt ? fmt.format(new Date(retrievedAt)) : "—";
  return (
    <figure className={cn("rounded-[var(--radius-plate)] border border-rule bg-paper p-4 text-sm shadow-[var(--shadow-card)]", className)}>
      <figcaption className="font-medium text-ink">{name}</figcaption>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
        <dt className="text-ink-subtle">Universidad</dt>
        <dd>{university}</dd>
        {area && (
          <>
            <dt className="text-ink-subtle">Área</dt>
            <dd>{area}</dd>
          </>
        )}
        <dt className="text-ink-subtle">Actualizado</dt>
        <dd className="tabular">{retrievedAt ? <time dateTime={new Date(retrievedAt).toISOString()}>{date}</time> : date}</dd>
        <dt className="text-ink-subtle">Fuente</dt>
        <dd>
          <a href={sourceUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-prussian hover:underline">
            {sourceLabel}
            <ExternalLink aria-hidden className="size-3.5" />
            <span className="sr-only"> (se abre en una pestaña nueva)</span>
          </a>
        </dd>
      </dl>
    </figure>
  );
}
