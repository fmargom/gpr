import { cn } from "./cn";

const fmt = new Intl.DateTimeFormat("es-ES", { day: "2-digit", month: "short", year: "numeric", timeZone: "Europe/Madrid" });

/**
 * Etiqueta de herbario: la ficha pegada en la esquina inferior derecha de cada lámina.
 * Campos fijos y en este orden: código de catálogo, nombre, universidad, área,
 * fecha de recolección (= retrieved_at) y fuente oficial (enlace obligatorio).
 */
export function HerbariumLabel({
  code,
  name,
  university,
  area,
  retrievedAt,
  sourceUrl,
  sourceLabel = "Portal oficial",
  className,
}: {
  code: string;
  name: string;
  university: string;
  area?: string;
  retrievedAt?: string | Date | null;
  sourceUrl: string;
  sourceLabel?: string;
  className?: string;
}) {
  const date = retrievedAt ? fmt.format(new Date(retrievedAt)).replace(".", "") : "—";
  return (
    <figure
      className={cn(
        "relative max-w-sm border border-ink bg-paper p-4 text-ink shadow-[3px_3px_0_0_var(--paper-edge)]",
        className,
      )}
    >
      <div className="flex items-baseline justify-between gap-4 border-b border-ink pb-2">
        <span className="folio">Herbarium GPR</span>
        <span className="tabular font-mono text-xs tracking-wide">{code}</span>
      </div>
      <figcaption className="pt-3">
        <p className="font-display text-xl leading-tight italic [font-variation-settings:'opsz'_36]">{name}</p>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
          <dt className="folio pt-0.5 text-ink-subtle">Univ.</dt>
          <dd>{university}</dd>
          {area && (
            <>
              <dt className="folio pt-0.5 text-ink-subtle">Área</dt>
              <dd>{area}</dd>
            </>
          )}
          <dt className="folio pt-0.5 text-ink-subtle">Recol.</dt>
          <dd className="tabular font-mono text-[0.8125rem]">
            {retrievedAt ? <time dateTime={new Date(retrievedAt).toISOString()}>{date}</time> : date}
          </dd>
          <dt className="folio pt-0.5 text-ink-subtle">Fuente</dt>
          <dd>
            <a
              href={sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="underline decoration-chlorophyll decoration-1 underline-offset-[3px] hover:text-chlorophyll"
            >
              {sourceLabel}
              <span className="sr-only"> (se abre en una pestaña nueva)</span>
              <span aria-hidden> ↗</span>
            </a>
          </dd>
        </dl>
      </figcaption>
    </figure>
  );
}
