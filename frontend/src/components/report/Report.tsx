"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import type { ReportRequest } from "@/lib/chat";
import { GROUP_TYPE_LABEL } from "@/lib/labels";
import {
  type Alternative,
  fetchReport,
  loadReportRequest,
  type Report as ReportData,
  type Section,
} from "@/lib/report";
import { CitedText } from "../CitedText";
import { EmptyState, ErrorState, Spinner } from "../States";
import { AffinityChart } from "./AffinityChart";
import { ReportMap } from "./ReportMap";
import { SdgList } from "./SdgList";
import { TradeoffChart } from "./TradeoffChart";

type State =
  | { status: "loading"; slow: boolean }
  | { status: "empty" }
  | { status: "error"; message: string }
  | { status: "ok"; report: ReportData };

const SLOW_MS = 6000;
const AFFINITY_STYLE: Record<string, string> = {
  alta: "bg-green-50 text-green-800 border-green-200",
  media: "bg-amber-50 text-amber-800 border-amber-200",
  baja: "bg-surface text-muted border-line",
};

/**
 * Vista del informe (SCRUM-86): lee la petición que dejó el chat (perfil y consulta de la conversación),
 * llama a POST /report y pinta las secciones narrativas con sus gráficas, las alternativas y las fuentes.
 * Estados: cargando, error (con reintento), sin conversación previa y sin resultados.
 */
export function Report() {
  const [state, setState] = useState<State>({ status: "loading", slow: false });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const req: ReportRequest | null = loadReportRequest();
    if (!req) {
      setState({ status: "empty" });
      return;
    }
    const ctrl = new AbortController();
    setState({ status: "loading", slow: false });
    const slowTimer = setTimeout(() => setState((s) => (s.status === "loading" ? { ...s, slow: true } : s)), SLOW_MS);
    fetchReport(req, ctrl.signal)
      .then((report) => setState({ status: "ok", report }))
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setState({ status: "error", message: err instanceof ApiError ? err.message : "Error inesperado" });
      })
      .finally(() => clearTimeout(slowTimer));
    return () => {
      ctrl.abort();
      clearTimeout(slowTimer);
    };
  }, [retry]);

  if (state.status === "loading") {
    return (
      <div className="space-y-4">
        <Spinner label="Preparando tu informe con las alternativas y sus gráficas…" />
        {state.slow && (
          <p role="status" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
            Está tardando más de lo normal: el servidor puede estar arrancando o el redactor, ocupado. Espera unos
            segundos.
          </p>
        )}
        <div aria-hidden className="animate-pulse space-y-3">
          <div className="h-8 w-2/3 rounded bg-line" />
          <div className="h-4 w-full rounded bg-line" />
          <div className="h-48 rounded-xl bg-line" />
        </div>
      </div>
    );
  }
  if (state.status === "empty") {
    return (
      <EmptyState title="Todavía no hay ningún informe que mostrar">
        <p>
          El informe se genera desde el asistente, cuando ya conoce tu tema y tu perfil.{" "}
          <Link href="/chat" className="font-medium text-brand hover:underline">
            Ir al asistente
          </Link>
        </p>
      </EmptyState>
    );
  }
  if (state.status === "error") {
    return (
      <ErrorState
        title="No se ha podido generar el informe"
        message={state.message}
        onRetry={() => setRetry((n) => n + 1)}
      />
    );
  }

  const { report } = state;
  if (report.status === "no_results") {
    return (
      <EmptyState title={report.title}>
        <p>{report.summary}</p>
        {report.suggestions.length > 0 && (
          <ul className="mt-3 flex flex-wrap justify-center gap-2">
            {report.suggestions.map((s) => (
              <li key={s}>
                <Link
                  href={`/chat?${new URLSearchParams({ q: s })}`}
                  className="rounded-full border border-line bg-white px-3 py-1 text-ink hover:border-brand hover:text-brand"
                >
                  {s}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </EmptyState>
    );
  }

  const charts: Record<string, React.ReactNode> = {
    affinity: <AffinityChart data={report.charts.affinity} />,
    tradeoff: <TradeoffChart data={report.charts.tradeoff} />,
    map: <ReportMap data={report.charts.map} />,
    sdg: <SdgList data={report.charts.sdg} />,
  };

  return (
    <article>
      <header>
        <p className="text-sm font-medium text-brand">Tu sugerencia completa</p>
        <h1 className="mt-1 text-2xl font-bold leading-tight text-ink sm:text-3xl">{report.title}</h1>
        <p className="mt-3 text-lg text-muted">
          <CitedText text={report.summary} sources={report.sources} />
        </p>
        <nav aria-label="Secciones del informe" className="mt-4 flex flex-wrap gap-2 text-sm print:hidden">
          {report.sections.map((s) => (
            <a
              key={s.id}
              href={`#${s.id}`}
              className="rounded-full border border-line px-3 py-1 text-muted hover:text-ink"
            >
              {s.title}
            </a>
          ))}
        </nav>
      </header>

      {report.sections.map((s) => (
        <ReportSection key={s.id} section={s} report={report} chart={s.chart ? charts[s.chart] : null} />
      ))}

      <section id="fuentes" className="mt-10 border-t border-line pt-6">
        <h2 className="text-lg font-semibold text-ink">Fuentes oficiales</h2>
        <ol className="mt-2 space-y-1 text-sm">
          {report.sources.map((s) => (
            <li key={s.n}>
              <span className="mr-1.5 font-semibold text-brand-strong">[{s.n}]</span>
              <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-ink hover:underline">
                {s.group_name} ({s.university_code}) ↗
              </a>
            </li>
          ))}
        </ol>
        <details className="mt-4 text-xs text-subtle">
          <summary className="cursor-pointer select-none">Cómo se ha elaborado este informe</summary>
          <p className="mt-1">
            El orden de las alternativas y todas las cifras salen del recomendador (pesos{" "}
            {report.traceability.weights_version}, {report.traceability.candidates} grupos con evidencia), no del modelo
            de lenguaje.{" "}
            {report.traceability.narrative === "template"
              ? "El texto se ha compuesto con plantillas."
              : "El texto lo redacta un modelo de lenguaje solo con esos datos, y se comprueba que cada cita, nombre y cifra existe en ellos."}
          </p>
          <p className="mt-1 break-words font-mono">{report.traceability.search_query}</p>
        </details>
        <p className="mt-6 flex flex-wrap gap-4 text-sm font-medium print:hidden">
          <Link href="/chat" className="text-brand hover:underline">
            ← Volver a la conversación
          </Link>
          <button type="button" onClick={() => window.print()} className="text-muted hover:text-ink hover:underline">
            Imprimir o guardar en PDF
          </button>
        </p>
      </section>
    </article>
  );
}

function ReportSection({
  section: s,
  report,
  chart,
}: {
  section: Section;
  report: ReportData;
  chart: React.ReactNode;
}) {
  const alternatives =
    s.id === "recommendation"
      ? report.alternatives.slice(0, 1)
      : s.id === "alternatives"
        ? report.alternatives.slice(1)
        : [];
  return (
    <section id={s.id} className="mt-10 scroll-mt-20">
      <h2 className="text-xl font-semibold text-ink">{s.title}</h2>
      <p className="mt-2 whitespace-pre-wrap leading-relaxed text-ink">
        <CitedText text={s.body} sources={report.sources} />
      </p>
      {s.id === "profile" && <ProfileChips report={report} />}
      {alternatives.length > 0 && (
        <ol className={`mt-4 grid gap-3 ${alternatives.length > 1 ? "md:grid-cols-2" : ""}`}>
          {alternatives.map((a) => (
            <li key={a.group_id}>
              <AlternativeCard alt={a} />
            </li>
          ))}
        </ol>
      )}
      {chart && <div className="mt-4">{chart}</div>}
    </section>
  );
}

function ProfileChips({ report }: { report: ReportData }) {
  const p = report.profile;
  const items = [
    ["Interés", p.interest_area],
    ["Formación", p.education],
    ["Skills", p.skills.join(", ")],
    ["Ubicación", p.preferred_cities.join(" o ") || p.location],
    ["Movilidad", p.mobility === true ? "sí" : p.mobility === false ? "no" : null],
    ["Objetivo", p.goal],
  ] as const;
  return (
    <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
      {items.map(([label, value]) => (
        <div key={label} className="rounded-lg border border-line px-3 py-2">
          <dt className="text-xs text-subtle">{label}</dt>
          <dd className={value ? "text-ink" : "text-subtle"}>{value || "No indicado"}</dd>
        </div>
      ))}
    </dl>
  );
}

function AlternativeCard({ alt: a }: { alt: Alternative }) {
  const href = `/grupos/${a.group_id}?${new URLSearchParams({ volver: "/informe" })}`;
  return (
    <article className="h-full rounded-xl border border-line bg-white p-4">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="inline-grid size-5 place-items-center rounded-full bg-ink font-semibold text-white">
          {a.n}
        </span>
        <span className="rounded-full bg-brand-soft px-2 py-0.5 font-medium text-brand-strong">
          {a.university_code}
        </span>
        <span className="rounded-full bg-surface px-2 py-0.5 text-muted">
          {GROUP_TYPE_LABEL[a.group_type] ?? a.group_type}
        </span>
        <span className={`ml-auto rounded-full border px-2 py-0.5 font-medium ${AFFINITY_STYLE[a.affinity]}`}>
          Afinidad {a.affinity} · {Math.round(100 * a.score)} %
        </span>
      </div>
      <h3 className="mt-2 font-semibold leading-snug text-ink">
        <Link href={href} className="hover:text-brand hover:underline">
          {a.group_name}
          {a.acronym && <span className="font-normal text-subtle"> ({a.acronym})</span>}
        </Link>
      </h3>
      <p className="text-sm text-muted">
        {a.university_name} · {a.city} · {a.n_lines} líneas
        {a.n_researchers != null && ` · ${a.n_researchers} investigadores`}
      </p>
      <p className="mt-2 text-sm text-ink">
        <CitedText text={a.tradeoff} />
      </p>
      {a.evidence.lines.length > 0 && (
        <ul aria-label="Líneas que encajan" className="mt-2 flex flex-wrap gap-1.5">
          {a.evidence.lines.map((l) => (
            <li key={l.line_id} className="rounded-md border border-line bg-surface px-2 py-0.5 text-xs text-ink">
              {l.name}
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
        {a.pros.length > 0 && <ProsCons title="A favor" items={a.pros} mark="+" tone="text-green-700" />}
        {a.cons.length > 0 && <ProsCons title="A tener en cuenta" items={a.cons} mark="−" tone="text-amber-700" />}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm font-medium">
        <Link href={href} className="text-brand hover:underline">
          Ver detalle →
        </Link>
        <a
          href={a.official_url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-muted hover:text-ink hover:underline"
        >
          Fuente oficial ↗
          {a.retrieved_at && <span className="font-normal text-subtle"> (leída el {a.retrieved_at})</span>}
        </a>
      </div>
    </article>
  );
}

function ProsCons({ title, items, mark, tone }: { title: string; items: string[]; mark: string; tone: string }) {
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-subtle">{title}</p>
      <ul className="mt-1 space-y-1">
        {items.map((x) => (
          <li key={x} className="flex gap-1.5 text-ink">
            <span aria-hidden className={`font-semibold ${tone}`}>
              {mark}
            </span>
            {x}
          </li>
        ))}
      </ul>
    </div>
  );
}
