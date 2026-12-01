"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "@/lib/api";
import type { ReportRequest } from "@/lib/chat";
import { GROUP_TYPE_LABEL } from "@/lib/labels";
import {
  type Alternative,
  fetchReport,
  loadReportRequest,
  type Report as ReportData,
  type Section as SectionData,
  type SectionId,
} from "@/lib/report";
import {
  Button,
  ButtonLink,
  catalogCode,
  GerminatingPlate,
  hashSeed,
  HerbariumLabel,
  Reveal,
  RevealItem,
  Section,
  Stat,
  StatRow,
  Tag,
} from "@/components/ui";
import { FeedbackButtons } from "../FeedbackButtons";
import { AffinityBreakdown, AffinityChart } from "./AffinityChart";
import { Opportunities } from "./Opportunities";
import { ReportMap } from "./ReportMap";
import { UniversityLogo } from "@/components/UniversityLogo";
import { ReportText } from "./ReportText";
import { SdgList } from "./SdgList";
import { TradeoffChart } from "./TradeoffChart";

type State =
  | { status: "loading"; slow: boolean }
  | { status: "empty" }
  | { status: "error"; message: string }
  | { status: "ok"; report: ReportData };

const SLOW_MS = 6000;
const longDate = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long", year: "numeric" });
const pad = (n: number) => String(n).padStart(2, "0");

/**
 * Informe personalizado como «cuaderno de expedición» (SCRUM-86, rediseñado en SCRUM-118 con el design system
 * Herbario): portada con el perfil → especímenes recomendados con el porqué → localidades → comparación →
 * oportunidades abiertas → siguientes pasos y fuentes. Lee la petición que dejó el chat y llama a POST /report.
 * Tiene estilos de impresión propios (globals.css, `.report-*`): es un entregable que el estudiante se lleva.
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

  // Desde el menú del chat («Guardar informe en PDF»): /informe?imprimir=1 abre el diálogo al terminar.
  useEffect(() => {
    if (state.status !== "ok" || !new URLSearchParams(window.location.search).has("imprimir")) return;
    const t = setTimeout(() => window.print(), 800);
    window.history.replaceState(null, "", "/informe");
    return () => clearTimeout(t);
  }, [state.status]);

  if (state.status === "loading") {
    return (
      <Shell>
        <p className="text-sm text-ink-subtle">Informe</p>
        <h1 className="mt-4 max-w-[16ch] font-display text-display font-light tracking-[-0.03em]">
          Preparando tu informe…
        </h1>
        <div className="mt-10 max-w-md">
          <GerminatingPlate label="Buscando grupos y preparando las gráficas…" />
        </div>
        {state.slow && (
          <p role="status" className="mt-6 max-w-[60ch] border-l-2 border-oxide bg-oxide-wash px-4 py-3 text-ink">
            Está tardando más de lo normal: el servidor puede estar arrancando o el redactor, ocupado. Espera unos
            segundos.
          </p>
        )}
      </Shell>
    );
  }
  if (state.status === "empty") {
    return (
      <Notice kicker="Sin informe" title="Todavía no hay ningún informe">
        <p>El informe se genera desde el asistente, cuando ya conoce tu tema y tu perfil.</p>
        <ButtonLink href="/chat" arrow className="mt-8">
          Ir al asistente
        </ButtonLink>
      </Notice>
    );
  }
  if (state.status === "error") {
    return (
      <Notice kicker="Error" title="No se ha podido generar el informe">
        <p role="alert">{state.message}</p>
        <Button arrow className="mt-8" onClick={() => setRetry((n) => n + 1)}>
          Reintentar
        </Button>
      </Notice>
    );
  }

  const { report } = state;
  if (report.status === "no_results") {
    return (
      <Notice kicker="Sin resultados" title={report.title}>
        <p>{report.summary}</p>
        {report.suggestions.length > 0 && (
          <>
            <p className="folio mt-8 text-ink-subtle">Prueba a explorar</p>
            <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-3">
              {report.suggestions.map((s) => (
                <li key={s}>
                  <Link
                    href={`/chat?${new URLSearchParams({ q: s })}`}
                    className="font-display text-xl italic underline decoration-rule decoration-1 underline-offset-4 hover:decoration-prussian"
                  >
                    {s}
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </Notice>
    );
  }
  return <Notebook report={report} />;
}

function Shell({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-[88rem] px-4 py-14 sm:px-8 sm:py-20">{children}</div>;
}

function Notice({ kicker, title, children }: { kicker: string; title: ReactNode; children: ReactNode }) {
  return (
    <Shell>
      <p className="folio text-ink-subtle">Informe · {kicker}</p>
      <h1 className="mt-4 max-w-[18ch] font-display text-display font-light tracking-[-0.03em] text-balance">{title}</h1>
      <div className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-muted">{children}</div>
    </Shell>
  );
}

type Chapter = { id: string; kicker: string; title: ReactNode; content: ReactNode };

function Notebook({ report }: { report: ReportData }) {
  const sec = (id: SectionId) => report.sections.find((s) => s.id === id);
  const p = report.profile;
  const alts = report.alternatives;
  const folio = `EXP·${String(hashSeed(report.generated_at + report.title) % 10000).padStart(4, "0")}`;
  const date = longDate.format(new Date(report.generated_at));
  const interest = p.interest_area || report.traceability.search_query;

  const chapters: Chapter[] = [];
  const body = (s: SectionData | undefined) =>
    s ? (
      <div className="max-w-[64ch] text-lg leading-relaxed whitespace-pre-wrap text-ink-muted">
        <ReportText text={s.body} sources={report.sources} />
      </div>
    ) : null;

  chapters.push({
    id: "perfil",
    kicker: "Resumen",
    title: <>Lo que sabemos <em>de ti</em></>,
    content: (
      <>
        {body(sec("profile"))}
        <FieldNotes report={report} />
      </>
    ),
  });
  if (alts.length > 0)
    chapters.push({
      id: "especimenes",
      kicker: "Recomendaciones",
      title: "Grupos recomendados y por qué",
      content: (
        <>
          {body(sec("recommendation"))}
          <Reveal as="ol" className="mt-12 space-y-16">
            {alts.map((a) => (
              <RevealItem as="li" key={a.group_id}>
                <SpecimenEntry alt={a} report={report} lead={a.n === alts[0].n} />
              </RevealItem>
            ))}
          </Reveal>
          <div className="mt-16">
            <AffinityChart data={report.charts.affinity} />
          </div>
        </>
      ),
    });
  if (report.charts.map.universities.length > 0)
    chapters.push({
      id: "localidades",
      kicker: "Localidades",
      title: <>Dónde <em>crecen</em></>,
      content: (
        <>
          {body(sec("location"))}
          <div className="mt-10">
            <ReportMap data={report.charts.map} />
          </div>
        </>
      ),
    });
  if (alts.length > 1)
    chapters.push({
      id: "comparacion",
      kicker: "Comparación",
      title: <>Qué ganas, <em>qué cedes</em></>,
      content: (
        <>
          {body(sec("alternatives"))}
          <div className="mt-10">
            <TradeoffChart data={report.charts.tradeoff} />
          </div>
          {report.charts.sdg.goals.length > 0 && (
            <div className="mt-16">
              {body(sec("impact"))}
              <div className="mt-8">
                <SdgList data={report.charts.sdg} />
              </div>
            </div>
          )}
        </>
      ),
    });
  chapters.push({
    id: "oportunidades",
    kicker: "Convocatorias",
    title: <>Puertas <em className="text-minium">abiertas</em></>,
    content: (
      <>
        <p className="mb-8 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
          Becas, contratos y plazas abiertas o próximas que encajan con tu interés, ordenadas por afinidad. El número
          grande son los días que quedan para el cierre.
        </p>
        <Opportunities interest={interest} alternatives={alts} />
      </>
    ),
  });
  chapters.push({
    id: "siguientes-pasos",
    kicker: "Siguientes pasos",
    title: <>Antes de la <em>próxima salida</em></>,
    content: (
      <>
        {body(sec("next_steps"))}
        <Sources report={report} />
      </>
    ),
  });

  return (
    <article className="report mx-auto max-w-[88rem] px-4 sm:px-8">
      {/* Portada */}
      <header className="report-cover relative border-b border-rule pb-12 pt-10 sm:pt-12">
        <div className="flex flex-wrap items-baseline justify-between gap-4">
          <p className="text-sm font-medium text-ink-subtle">InvestigaES · Informe de orientación</p>
          <p className="tabular font-mono text-xs text-ink-subtle">
            {folio} · <time dateTime={report.generated_at}>{date}</time>
          </p>
        </div>
        <div className="mt-12 grid gap-10 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <p className="text-sm text-prussian">Informe sobre</p>
            <h1 className="mt-3 font-display text-display font-light tracking-[-0.035em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50]">
              {interest ? <em>{interest}</em> : report.title}
            </h1>
            <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
              <ReportText text={report.summary} sources={report.sources} />
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-6 print:hidden">
              <Button variant="ink" onClick={() => window.print()}>
                Imprimir o guardar en PDF
              </Button>
              <ButtonLink href="/" variant="quiet">
                Volver a la conversación
              </ButtonLink>
            </div>
          </div>
        </div>
        <StatRow className="mt-14">
          <Stat value={alts.length} label="Grupos" />
          <Stat value={report.traceability.candidates} label="Grupos examinados" />
          <Stat value={alts[0] ? `${Math.round(100 * alts[0].score)} %` : "—"} label="Afinidad máxima" />
          <Stat value={new Set(alts.map((a) => a.university_code)).size} label="Universidades" />
        </StatRow>
      </header>

      <div className="relative mt-16">
        <ChapterIndex chapters={chapters} />
        {chapters.map((c, i) => (
          <Section key={c.id} id={c.id} number={i + 1} kicker={c.kicker} title={c.title} className="report-section scroll-mt-20">
            {c.content}
          </Section>
        ))}
      </div>
    </article>
  );
}

/** Índice lateral fijo (xl): marca el capítulo en lectura. Lectura sobria, sin parallax. */
function ChapterIndex({ chapters }: { chapters: Chapter[] }) {
  const [current, setCurrent] = useState(chapters[0]?.id);
  useEffect(() => {
    const els = chapters.map((c) => document.getElementById(c.id)).filter((e): e is HTMLElement => !!e);
    const io = new IntersectionObserver(
      (entries) => {
        const vis = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (vis[0]) setCurrent(vis[0].target.id);
      },
      { rootMargin: "-30% 0px -60% 0px" },
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [chapters]);
  return (
    <nav aria-label="Capítulos del informe" className="report-index mb-12 print:hidden">
      <ol className="flex flex-wrap gap-x-6 gap-y-2 border-y border-rule py-3">
        {chapters.map((c, i) => (
          <li key={c.id}>
            <a
              href={`#${c.id}`}
              aria-current={current === c.id ? "true" : undefined}
              className={`folio inline-flex gap-2 border-b pb-0.5 transition-colors duration-200 ${
                current === c.id ? "border-prussian text-ink" : "border-transparent text-ink-subtle hover:text-ink"
              }`}
            >
              <span className="tabular">§ {pad(i + 1)}</span>
              {c.kicker}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function FieldNotes({ report }: { report: ReportData }) {
  const p = report.profile;
  const items: [string, string | null][] = [
    ["Interés", p.interest_area],
    ["Formación", p.education],
    ["Skills", p.skills.join(", ") || null],
    ["Ubicación", p.preferred_cities.join(" o ") || p.location],
    ["Movilidad", p.mobility === true ? "Dispuesto a moverse" : p.mobility === false ? "Prefiere no moverse" : null],
    ["Objetivo", p.goal],
  ];
  return (
    <dl className="mt-10 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
      {items.map(([label, value]) => (
        <div key={label} className="border-t border-ink py-3">
          <dt className="folio text-ink-subtle">{label}</dt>
          <dd className={`mt-1.5 font-display text-xl leading-snug [font-variation-settings:'opsz'_36] ${value ? "italic text-ink" : "text-ink-subtle"}`}>
            {value || "Sin anotar"}
          </dd>
        </div>
      ))}
    </dl>
  );
}


const ROLE_LABEL: Record<string, string> = { director: "dirige el grupo", member: "miembro", collaborator: "colaborador/a" };

function SpecimenEntry({ alt: a, report, lead }: { alt: Alternative; report: ReportData; lead: boolean }) {
  const href = `/grupos/${a.group_id}?${new URLSearchParams({ volver: "/informe" })}`;
  const area = GROUP_TYPE_LABEL[a.group_type] ?? a.group_type;
  return (
    <article className="report-avoid-break grid gap-8 lg:grid-cols-9" aria-labelledby={`esp-${a.group_id}`}>
      <div className="relative lg:col-span-4">
        {lead && <p className="mb-2 text-sm font-medium text-prussian">Recomendación principal</p>}
        <div className="mb-3 flex items-center gap-3">
          <UniversityLogo code={a.university_code} name={a.university_name} size="lg" />
          <p className="text-sm text-ink-muted">{a.university_name}</p>
        </div>
        <HerbariumLabel
          code={catalogCode(a.university_code, area, a.group_id)}
          name={a.group_name}
          university={a.university_name}
          area={a.city}
          retrievedAt={a.retrieved_at}
          sourceUrl={a.official_url}
        />
      </div>
      <div className="lg:col-span-5">
        <div className="flex flex-wrap items-center gap-2">
          <Tag tone={a.affinity === "alta" ? "prussian" : "outline"}>Afinidad {a.affinity}</Tag>
          <Tag>{a.university_code}</Tag>
          <Tag>{area}</Tag>
        </div>
        <h3 id={`esp-${a.group_id}`} className="mt-4 font-display text-3xl leading-tight font-light tracking-[-0.02em] text-balance [font-variation-settings:'opsz'_72]">
          <span className="tabular mr-3 align-middle font-mono text-base text-ink-subtle">{pad(a.n)}</span>
          {a.group_name}
          {a.acronym && <span className="text-ink-subtle"> ({a.acronym})</span>}
        </h3>
        <p className="tabular mt-3 font-mono text-sm text-ink-muted">
          {Math.round(100 * a.score)} % · {a.n_lines} líneas
          {a.n_researchers != null && ` · ${a.n_researchers} investigadores`} · {a.city}
        </p>
        <p className="mt-5 max-w-[60ch] leading-relaxed text-ink">
          <ReportText text={a.tradeoff} sources={report.sources} />
        </p>

        <p className="folio mt-8 text-ink-subtle">El porqué</p>
        <div className="mt-3">
          <AffinityBreakdown components={report.charts.affinity.components} values={a.components} contributions={a.contributions} />
        </div>

        {a.evidence.lines.length > 0 && (
          <>
            <p className="folio mt-8 text-ink-subtle">Líneas que encajan</p>
            <ul className="mt-2 space-y-1">
              {a.evidence.lines.map((l) => (
                <li key={l.line_id} className="flex gap-3 text-ink">
                  <span aria-hidden className="text-prussian">—</span>
                  {l.name}
                </li>
              ))}
            </ul>
          </>
        )}
        {(a.evidence.capabilities?.length ?? 0) > 0 && (
          <>
            <p className="folio mt-8 text-ink-subtle">Capacidades que encajan</p>
            <ul className="mt-2 space-y-1">
              {a.evidence.capabilities?.map((c) => (
                <li key={c.capability_id} className="flex gap-3 text-ink">
                  <span aria-hidden className="text-prussian">—</span>
                  <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="underline-offset-2 hover:underline">
                    {c.name}
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}
        {(a.people?.length ?? 0) > 0 && (
          <>
            <p className="folio mt-8 text-ink-subtle">Con quién hablar</p>
            <ul className="mt-2 space-y-1">
              {a.people?.map((p) => (
                <li key={p.name} className="flex gap-3 text-ink">
                  <span aria-hidden className="text-prussian">—</span>
                  <span>
                    {p.profile_url ? (
                      <a href={p.profile_url} target="_blank" rel="noopener noreferrer" className="underline-offset-2 hover:underline">
                        {p.name}
                      </a>
                    ) : (
                      p.name
                    )}
                    <span className="text-ink-muted">
                      {[ROLE_LABEL[p.role ?? ""], p.relevant_papers > 0 && `${p.relevant_papers} publicaciones afines`]
                        .filter(Boolean)
                        .map((x) => ` · ${x}`)
                        .join("")}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
        {(a.papers?.length ?? 0) > 0 && (
          <>
            <p className="folio mt-8 text-ink-subtle">
              {a.papers?.some((p) => p.relevant) ? "Publicaciones que te pueden interesar" : "Publicaciones recientes"}
            </p>
            <ul className="mt-2 space-y-2">
              {a.papers?.map((p) => (
                <li key={p.title} className="flex gap-3 text-ink">
                  <span aria-hidden className="text-prussian">—</span>
                  <span>
                    {p.url ? (
                      <a href={p.url} target="_blank" rel="noopener noreferrer" className="underline-offset-2 hover:underline">
                        {p.title}
                      </a>
                    ) : (
                      p.title
                    )}
                    <span className="tabular font-mono text-sm text-ink-muted">
                      {[p.year, p.venue].filter(Boolean).map((x) => ` · ${x}`).join("")}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
        {(a.pros.length > 0 || a.cons.length > 0) && (
          <div className="mt-8 grid gap-6 sm:grid-cols-2">
            {a.pros.length > 0 && <Notes title="A favor" items={a.pros} mark="+" />}
            {a.cons.length > 0 && <Notes title="A tener en cuenta" items={a.cons} mark="−" />}
          </div>
        )}
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 print:hidden">
          <ButtonLink href={href} variant="quiet" arrow>
            Ver la ficha completa
          </ButtonLink>
          <FeedbackButtons
            query={report.traceability.search_query}
            groupId={a.group_id}
            weightsVersion={report.traceability.weights_version}
          />
        </div>
      </div>
    </article>
  );
}

function Notes({ title, items, mark }: { title: string; items: string[]; mark: string }) {
  return (
    <div className="border-t border-ink pt-3">
      <p className="folio text-ink-subtle">{title}</p>
      <ul className="mt-2 space-y-1.5 text-sm">
        {items.map((x) => (
          <li key={x} className="flex gap-2 text-ink">
            <span aria-hidden className="tabular w-3 font-mono text-ink-subtle">
              {mark}
            </span>
            {x}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Sources({ report }: { report: ReportData }) {
  const t = report.traceability;
  return (
    <div className="mt-14">
      <p className="folio text-ink-subtle">Fuentes oficiales</p>
      <ol className="mt-3 border-b border-rule">
        {report.sources.map((s) => (
          <li key={s.n} className="grid grid-cols-[3rem_1fr] gap-2 border-t border-rule py-2.5 text-sm">
            <span className="tabular font-mono text-ink-subtle">[{s.n}]</span>
            <span>
              <a
                href={s.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-ink underline decoration-rule decoration-1 underline-offset-4 hover:decoration-prussian"
              >
                {s.group_name}
                <span className="sr-only"> (se abre en una pestaña nueva)</span>
              </a>{" "}
              <span className="tabular font-mono text-ink-subtle">{s.university_code}</span>
              <span className="report-url tabular hidden break-all font-mono text-xs text-ink-subtle print:block">{s.url}</span>
            </span>
          </li>
        ))}
      </ol>
      <div className="mt-10 max-w-[64ch] border-l border-ink pl-4 text-sm text-ink-muted">
        <p className="folio text-ink-subtle">Método</p>
        <p className="mt-2">
          El orden de los grupos y todas las cifras salen del recomendador (pesos{" "}
          <span className="tabular font-mono">{t.weights_version}</span>,{" "}
          <span className="tabular font-mono">{t.candidates}</span> grupos con evidencia), no del modelo de lenguaje.{" "}
          {t.narrative === "template"
            ? "El texto se ha compuesto con plantillas."
            : "El texto lo redacta un modelo de lenguaje solo con esos datos, y se comprueba que cada cita, nombre y cifra existe en ellos."}
        </p>
        <p className="tabular mt-2 break-words font-mono text-xs text-ink-subtle">Consulta: {t.search_query}</p>
      </div>
    </div>
  );
}
