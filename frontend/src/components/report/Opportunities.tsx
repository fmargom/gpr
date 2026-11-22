"use client";

import { useEffect, useState } from "react";
import { apiBaseUrl, withTimeout } from "@/lib/api";
import type { Alternative } from "@/lib/report";
import type { OpportunitiesResponse, Opportunity } from "@/types/domain";
import { Tag } from "@/components/ui";

const TYPE_LABEL: Record<string, string> = {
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
const dateFmt = new Intl.DateTimeFormat("es-ES", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });

function daysLeft(deadline: string): number {
  const today = new Date();
  const t = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((Date.parse(`${deadline}T00:00:00Z`) - t) / 86_400_000);
}

type State = { status: "loading" } | { status: "error" } | { status: "ok"; items: Opportunity[] };

/**
 * Oportunidades abiertas relacionadas (SCRUM-118): GET /opportunities ordenadas por afinidad con el interés del
 * estudiante. Se marcan las ligadas a alguno de sus especímenes y el plazo restante en mono (óxido si quedan ≤ 14
 * días). Si la API no responde, la sección lo dice sin romper el informe.
 */
export function Opportunities({ interest, alternatives }: { interest: string; alternatives: Alternative[] }) {
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    const ctrl = new AbortController();
    const params = new URLSearchParams({ profile: interest.slice(0, 1000), limit: "6", min_score: "0.25" });
    fetch(`${apiBaseUrl()}/opportunities?${params}`, { signal: withTimeout(ctrl.signal, 30_000), cache: "no-store" })
      .then((r) => (r.ok ? (r.json() as Promise<OpportunitiesResponse>) : Promise.reject(new Error(String(r.status)))))
      .then((d) => setState({ status: "ok", items: d.items }))
      .catch(() => {
        if (!ctrl.signal.aborted) setState({ status: "error" });
      });
    return () => ctrl.abort();
  }, [interest]);

  if (state.status === "loading")
    return (
      <p role="status" className="folio text-ink-subtle">
        Buscando convocatorias abiertas…
      </p>
    );
  if (state.status === "error" || state.items.length === 0)
    return (
      <p className="max-w-[60ch] text-ink-muted">
        {state.status === "error"
          ? "Ahora mismo no se han podido consultar las convocatorias. Vuelve a abrir el informe más tarde."
          : "No hay convocatorias abiertas que encajen con tu interés en este momento."}
      </p>
    );

  const byGroup = new Map(alternatives.map((a) => [a.group_id, a]));
  return (
    <ol className="border-b border-rule">
      {state.items.map((o) => {
        const left = o.deadline ? daysLeft(o.deadline) : null;
        const related = o.group_ids.map((id) => byGroup.get(id)).filter((a): a is Alternative => !!a);
        return (
          <li key={o.id} className="report-avoid-break grid gap-x-6 gap-y-2 border-t border-rule py-5 sm:grid-cols-[9rem_1fr]">
            <div className="flex items-baseline gap-3 sm:block">
              <p className="tabular font-mono text-2xl leading-none text-ink">
                {left == null ? "—" : left <= 0 ? "hoy" : left}
                {left != null && left > 0 && <span className="ml-1 text-xs text-ink-subtle">{left === 1 ? "día" : "días"}</span>}
              </p>
              <p className="folio mt-1 text-ink-subtle">
                {o.deadline ? <time dateTime={o.deadline}>{dateFmt.format(new Date(`${o.deadline}T00:00:00Z`))}</time> : "Sin plazo publicado"}
              </p>
            </div>
            <div>
              <div className="flex flex-wrap gap-2">
                <Tag>{TYPE_LABEL[o.type] ?? o.type}</Tag>
                {o.status === "upcoming" && <Tag>Próxima</Tag>}
                {left != null && left <= 14 && <Tag tone="oxide">Plazo cercano</Tag>}
                {related.map((a) => (
                  <Tag key={a.group_id} tone="chlorophyll">
                    Espécimen {String(a.n).padStart(2, "0")}
                  </Tag>
                ))}
              </div>
              <h3 className="mt-2 font-display text-xl leading-snug [font-variation-settings:'opsz'_36]">
                <a
                  href={o.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline decoration-rule decoration-1 underline-offset-4 transition-colors duration-200 hover:decoration-chlorophyll"
                >
                  {o.title}
                  <span className="sr-only"> (se abre en una pestaña nueva)</span>
                  <span aria-hidden> ↗</span>
                </a>
              </h3>
              <p className="mt-1 text-sm text-ink-muted">
                {[o.organization, o.location, o.level].filter(Boolean).join(" · ")}
                {o.score != null && <span className="tabular font-mono text-ink-subtle"> · afinidad {Math.round(100 * o.score)} %</span>}
              </p>
              <p className="folio mt-1 text-ink-subtle">Fuente: {o.source}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
