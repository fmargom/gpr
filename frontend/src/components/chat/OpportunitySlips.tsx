import { Tag } from "@/components/ui";
import type { Opportunity, OpportunityType } from "@/types/domain";

const TYPE_LABEL: Record<OpportunityType, string> = {
  phd: "Doctorado",
  postdoc: "Postdoc",
  contract: "Contrato",
  grant: "Ayuda",
  internship: "Prácticas",
  scholarship: "Beca",
  tfg: "TFG",
  tfm: "TFM",
  hosting_offer: "Grupo de acogida",
  other: "Otra",
};

const fmt = new Intl.DateTimeFormat("es-ES", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });

function daysLeft(deadline: string): number {
  const end = Date.UTC(+deadline.slice(0, 4), +deadline.slice(5, 7) - 1, +deadline.slice(8, 10));
  const now = new Date();
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((end - today) / 86_400_000);
}

function safeHref(url: string): string | null {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}

/** Oportunidades de /chat (SCRUM-122) como fichas de herbario: tipo, organización, plazo con cuenta atrás y enlace. */
export function OpportunitySlips({ items, note }: { items: Opportunity[]; note?: string | null }) {
  if (items.length === 0) return null;
  return (
    <section aria-label="Oportunidades abiertas" className="space-y-3">
      <p className="folio text-ink-subtle">Oportunidades abiertas · {items.length}</p>
      <ul className="grid gap-3 sm:grid-cols-2">
        {items.map((o) => {
          const left = o.deadline ? daysLeft(o.deadline) : null;
          const urgent = left !== null && left < 30;
          const href = safeHref(o.url);
          return (
            <li
              key={o.id}
              className="flex flex-col border border-ink bg-paper p-4 shadow-[3px_3px_0_0_var(--paper-edge)]"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink pb-2">
                <Tag tone="ink">{TYPE_LABEL[o.type] ?? o.type}</Tag>
                <span className="flex flex-wrap gap-1.5">
                  {o.status === "upcoming" && <Tag>Próxima</Tag>}
                  {o.uncertainty && (
                    <Tag
                      tone={o.uncertainty === "alta" ? "oxide" : "outline"}
                      title="Según la afinidad, si hay plazo publicado y la fuente"
                    >
                      Incertidumbre {o.uncertainty}
                    </Tag>
                  )}
                </span>
              </div>
              <p className="mt-3 font-display text-lg leading-snug italic text-balance">
                {href ? (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="decoration-chlorophyll decoration-1 underline-offset-4 hover:text-chlorophyll hover:underline"
                  >
                    {o.title}
                    <span className="sr-only"> (se abre en una pestaña nueva)</span>
                    <span aria-hidden className="not-italic"> ↗</span>
                  </a>
                ) : (
                  o.title
                )}
              </p>
              <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                {o.organization && (
                  <>
                    <dt className="folio pt-0.5 text-ink-subtle">Org.</dt>
                    <dd>{o.organization}</dd>
                  </>
                )}
                {o.location && (
                  <>
                    <dt className="folio pt-0.5 text-ink-subtle">Lugar</dt>
                    <dd>{o.location}</dd>
                  </>
                )}
                {o.eligibility_summary && (
                  <>
                    <dt className="folio pt-0.5 text-ink-subtle">Quién</dt>
                    <dd>{o.eligibility_summary}</dd>
                  </>
                )}
                <dt className="folio pt-0.5 text-ink-subtle">Plazo</dt>
                <dd className="tabular flex flex-wrap items-center gap-2 font-mono text-[0.8125rem]">
                  {o.deadline ? <time dateTime={o.deadline}>{fmt.format(new Date(o.deadline + "T00:00:00Z")).replace(".", "")}</time> : "Sin fecha publicada"}
                  {urgent && (
                    <Tag tone="oxide">{left === 0 ? "Cierra hoy" : `Quedan ${left} ${left === 1 ? "día" : "días"}`}</Tag>
                  )}
                </dd>
              </dl>
            </li>
          );
        })}
      </ul>
      {note && <p className="max-w-[68ch] border-l border-oxide pl-3 text-sm text-ink-muted">{note}</p>}
    </section>
  );
}
