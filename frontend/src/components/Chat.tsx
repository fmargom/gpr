"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, GerminatingPlate, Tag } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { type ChatMessage, type ChatResponse, contextChips, MAX_CHARS, type Profile, sendChat } from "@/lib/chat";
import { EXAMPLE_QUERIES } from "@/lib/labels";
import { saveReportRequest } from "@/lib/report";
import { FieldNote, stripStructured } from "./chat/FieldNote";
import { LightTable } from "./chat/LightTable";
import { OpportunitySlips } from "./chat/OpportunitySlips";
import { FeedbackButtons } from "./FeedbackButtons";
import { RecommendationCard } from "./RecommendationCard";

/** Pasado este tiempo se avisa de que el backend puede estar arrancando (plan gratuito de Render). */
const SLOW_MS = 4000;
/** La conversación se guarda en la pestaña para recuperarla al volver desde el detalle de un grupo. */
const STORAGE_KEY = "gpr-chat";

type Turn =
  | { role: "user"; content: string }
  | {
      role: "assistant";
      content: string;
      recommendations: ChatResponse["recommendations"];
      searchQuery?: string;
      sources?: ChatResponse["sources"];
      suggestions?: string[];
      /** Presente cuando hay información suficiente para el informe (SCRUM-82/85). */
      reportRequest?: ChatResponse["report_request"];
      /** Estado efectivo tras los refinamientos (SCRUM-54). */
      context?: ChatResponse["context"];
      mode?: ChatResponse["mode"];
      status?: ChatResponse["status"];
      comparison?: ChatResponse["comparison"];
      opportunities?: ChatResponse["opportunities"];
      opportunitiesNote?: string | null;
    };

type Status = { kind: "idle" } | { kind: "loading"; slow: boolean } | { kind: "error"; message: string };

const pad = (n: number) => String(n).padStart(2, "0");

/** Texto de la última consulta del usuario antes del turno `i` (para el feedback). */
function lastUserText(turns: Turn[], i: number): string {
  for (let j = i - 1; j >= 0; j--) if (turns[j].role === "user") return turns[j].content;
  return "";
}

/**
 * Asistente como cuaderno de campo del conservador del herbario (SCRUM-116): cada consulta es una entrada
 * numerada, la respuesta una nota con anotaciones y las recomendaciones, especímenes.
 */
export function Chat({ initialQuery = "" }: { initialQuery?: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const ctrlRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const started = useRef(false);
  const router = useRouter();

  async function ask(history: Turn[]) {
    ctrlRef.current?.abort();
    const ctrl = new AbortController();
    ctrlRef.current = ctrl;
    setStatus({ kind: "loading", slow: false });
    const slowTimer = setTimeout(() => setStatus((s) => (s.kind === "loading" ? { ...s, slow: true } : s)), SLOW_MS);
    const messages: ChatMessage[] = history.map(({ role, content }) => ({ role, content }));
    try {
      const res = await sendChat(messages, ctrl.signal);
      setTurns([
        ...history,
        {
          role: "assistant",
          content: res.reply,
          recommendations: res.recommendations,
          searchQuery: res.search_query,
          sources: res.sources,
          suggestions: res.suggestions,
          reportRequest: res.report_ready ? res.report_request : null,
          context: res.context ?? null,
          mode: res.mode,
          status: res.status,
          comparison: res.comparison ?? null,
          opportunities: res.opportunities ?? [],
          opportunitiesNote: res.opportunities_note ?? null,
        },
      ]);
      setStatus({ kind: "idle" });
    } catch (err) {
      if (ctrl.signal.aborted) return;
      setStatus({ kind: "error", message: err instanceof ApiError ? err.message : "Error inesperado" });
    } finally {
      clearTimeout(slowTimer);
    }
  }

  function send(text: string) {
    const content = text.trim();
    if (!content || status.kind === "loading") return;
    const history: Turn[] = [...turns, { role: "user", content }];
    setTurns(history);
    setDraft("");
    void ask(history);
  }

  // Al entrar: consulta inicial desde la home (/chat?q=...) o la conversación guardada en la pestaña.
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    if (initialQuery.trim().length > 0) {
      send(initialQuery);
      return;
    }
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY);
      if (saved) setTurns(JSON.parse(saved) as Turn[]);
    } catch {
      // Sin almacenamiento disponible: se empieza de cero.
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  useEffect(() => () => ctrlRef.current?.abort(), []);

  useEffect(() => {
    try {
      if (turns.length > 0) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(turns));
    } catch {
      // Ignorado: la conversación solo se pierde al recargar.
    }
  }, [turns]);

  useEffect(() => {
    if (turns.length === 0 && status.kind === "idle") return;
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    endRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [turns, status.kind]);

  function reset() {
    ctrlRef.current?.abort();
    setTurns([]);
    setStatus({ kind: "idle" });
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignorado.
    }
  }

  const from = `/chat`;
  const loading = status.kind === "loading";
  let entry = 0;

  return (
    <div className="flex flex-col">
      <div aria-live="polite" aria-busy={loading} className="flex flex-col">
        {turns.length === 0 && status.kind === "idle" && (
          <div className="border-t border-ink py-8">
            <p className="folio text-ink-subtle">Cuaderno en blanco</p>
            <p className="mt-3 max-w-[40ch] font-display text-2xl leading-snug font-light italic text-balance [font-variation-settings:'opsz'_72]">
              Cuéntame qué te gustaría investigar y buscaré en el herbario los grupos que encajan contigo.
            </p>
            <p className="mt-6 folio text-ink-subtle">Algunas consultas para empezar</p>
            <ul className="mt-2 divide-y divide-rule border-y border-rule">
              {EXAMPLE_QUERIES.slice(0, 4).map((q) => (
                <li key={q}>
                  <button
                    type="button"
                    onClick={() => send(q)}
                    className="group/q flex w-full items-center justify-between gap-4 py-3 text-left text-ink transition-colors duration-200 hover:text-chlorophyll"
                  >
                    <span>{q}</span>
                    <span aria-hidden className="font-mono text-sm transition-transform duration-200 group-hover/q:translate-x-1">
                      →
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {turns.map((t, i) => {
          if (t.role === "user") {
            entry += 1;
            return (
              <div key={i} className="grid gap-x-6 gap-y-2 border-t border-ink pt-6 pb-4 sm:grid-cols-[7rem_1fr]">
                <p className="folio text-ink-subtle">
                  <span className="tabular text-ink">Nº {pad(entry)}</span>
                  <span className="sm:block"> · Tu consulta</span>
                </p>
                <p className="max-w-[48ch] font-display text-xl leading-snug break-words whitespace-pre-wrap italic [font-variation-settings:'opsz'_48] sm:text-2xl">
                  {t.content}
                </p>
              </div>
            );
          }
          const isLast = i === turns.length - 1;
          const chips = contextChips(t.context);
          const opps = t.opportunities ?? [];
          const body = stripStructured(t.content, {
            comparison: t.comparison,
            opportunitiesNote: t.opportunitiesNote,
            hasOpportunities: opps.length > 0,
          });
          return (
            <div key={i} className="grid gap-x-6 gap-y-3 pb-10 sm:grid-cols-[7rem_1fr]">
              <div className="folio space-y-2 text-ink-subtle">
                <p>Conservador</p>
                {t.mode === "lexical" && (
                  <p title="Sin modelo de lenguaje: búsqueda directa y respuesta con plantilla">
                    <Tag>Sin LLM</Tag>
                  </p>
                )}
              </div>
              <div className="min-w-0 space-y-5">
                {(t.status === "no_results" || t.status === "off_topic") && (
                  <p className="folio text-oxide">
                    {t.status === "no_results" ? "Sin especímenes que encajen" : "Fuera del herbario"}
                  </p>
                )}
                {body && <FieldNote text={body} sources={t.sources} />}

                {chips.length > 0 && (
                  <ul aria-label="Filtros de la conversación" className="flex flex-wrap gap-1.5">
                    {chips.map((c) => (
                      <li key={c}>
                        <Tag>{c}</Tag>
                      </li>
                    ))}
                  </ul>
                )}

                {t.comparison && t.comparison.items.length > 0 && <LightTable comparison={t.comparison} />}

                {t.recommendations.length > 0 && (
                  <ol aria-label="Grupos recomendados" className="space-y-4">
                    {t.recommendations.map((r, k) => (
                      <li key={r.group_id}>
                        <RecommendationCard rec={r} n={k + 1} from={from} openBreakdown={isLast && k === 0} />
                        <FeedbackButtons
                          className="mt-2 justify-end"
                          query={t.searchQuery || lastUserText(turns, i)}
                          groupId={r.group_id}
                        />
                      </li>
                    ))}
                  </ol>
                )}

                {opps.length > 0 && <OpportunitySlips items={opps} note={t.opportunitiesNote} />}

                {t.suggestions && t.suggestions.length > 0 && (
                  <div>
                    <p className="folio mb-2 text-ink-subtle">Prueba a seguir por</p>
                    <ul aria-label="Sugerencias" className="flex flex-wrap gap-2">
                      {t.suggestions.map((sug) => (
                        <li key={sug}>
                          <button
                            type="button"
                            onClick={() => send(sug)}
                            disabled={loading}
                            className="inline-flex min-h-9 items-center gap-2 rounded-[var(--radius-plate)] border border-rule px-3 text-sm text-ink transition-colors duration-200 hover:border-ink disabled:opacity-45"
                          >
                            <span aria-hidden className="font-mono text-xs text-ink-subtle">+</span>
                            {sug}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {t.reportRequest && isLast && (
                  <ReportCta
                    profile={t.reportRequest.profile}
                    top={t.recommendations[0]?.group_name}
                    onOpen={() => {
                      saveReportRequest(t.reportRequest!);
                      router.push("/informe");
                    }}
                  />
                )}

                {t.searchQuery && (
                  <details className="text-xs text-ink-subtle">
                    <summary className="folio cursor-pointer select-none hover:text-ink">Ver la búsqueda realizada</summary>
                    <p className="mt-1 font-mono break-words">{t.searchQuery}</p>
                  </details>
                )}
              </div>
            </div>
          );
        })}

        {loading && (
          <div className="grid gap-x-6 gap-y-3 pb-10 sm:grid-cols-[7rem_1fr]">
            <p className="folio text-ink-subtle">Conservador</p>
            <div className="space-y-3">
              <GerminatingPlate label="Germinando la respuesta: buscando grupos que encajen…" />
              <p className="folio text-ink-subtle" aria-hidden>
                Germinando…
              </p>
              {status.slow && (
                <p role="status" className="max-w-[60ch] border-l border-oxide pl-3 text-sm text-ink-muted">
                  El servidor está despertando; la primera respuesta puede tardar hasta un minuto.
                </p>
              )}
            </div>
          </div>
        )}
        {status.kind === "error" && (
          <div role="alert" className="mb-8 rounded-[var(--radius-plate)] border border-oxide bg-oxide-wash p-5">
            <p className="folio text-oxide">Nota interrumpida</p>
            <p className="mt-2 font-display text-xl italic">No he podido responder</p>
            <p className="mt-1 text-sm text-ink-muted">{status.message}</p>
            <Button variant="ink" size="sm" className="mt-4" onClick={() => void ask(turns)}>
              Reintentar
            </Button>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(draft);
        }}
        className="sticky bottom-0 z-10 -mx-4 border-t border-ink bg-paper px-4 pt-3 pb-4 sm:mx-0 sm:px-0"
      >
        <div className="flex items-baseline justify-between">
          <label htmlFor="chat-input" className="folio text-ink-subtle">
            Nueva anotación
          </label>
          <span className="flex items-baseline gap-4">
            <span className="tabular folio text-ink-subtle" aria-hidden>
              {draft.length}/{MAX_CHARS}
            </span>
            {turns.length > 0 && (
              <button type="button" onClick={reset} className="folio text-ink-subtle underline-offset-4 hover:text-ink hover:underline">
                Empezar de nuevo
              </button>
            )}
          </span>
        </div>
        <div className="mt-1 flex items-end gap-3 border-b border-rule transition-colors duration-200 focus-within:border-chlorophyll">
          <textarea
            id="chat-input"
            rows={1}
            value={draft}
            maxLength={MAX_CHARS}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(draft);
              }
            }}
            placeholder="Quiero hacer un doctorado sobre visión por computador en agricultura…"
            className="field-sizing-content max-h-40 min-h-11 min-w-0 flex-1 resize-none bg-transparent py-2 font-display text-lg italic text-ink outline-none placeholder:text-ink-subtle"
          />
          <Button type="submit" variant="ink" size="sm" arrow className="mb-1.5" disabled={!draft.trim() || loading}>
            Anotar
          </Button>
        </div>
      </form>
    </div>
  );
}

/** Resumen de la recomendación y CTA al informe (SCRUM-85): la acción principal de la vista. */
function ReportCta({ profile, top, onOpen }: { profile: Profile; top?: string; onOpen: () => void }) {
  const facts = [
    profile.interest_area && ["Interés", profile.interest_area],
    profile.education && ["Formación", profile.education],
    profile.skills.length > 0 && ["Skills", profile.skills.join(", ")],
    (profile.location || profile.preferred_cities.length > 0) && [
      "Ubicación",
      `${profile.preferred_cities.join(" o ") || profile.location}${
        profile.mobility === true ? " (con movilidad)" : profile.mobility === false ? " (sin movilidad)" : ""
      }`,
    ],
    profile.goal && ["Objetivo", profile.goal],
  ].filter(Boolean) as [string, string][];
  return (
    <section aria-label="Informe completo" className="border border-ink bg-paper p-5 sm:p-6">
      <p className="folio text-chlorophyll">Ficha completa disponible</p>
      <h3 className="mt-2 font-display text-2xl leading-tight font-light text-balance">
        Ya tengo información suficiente para tu <em className="italic">informe</em>
      </h3>
      {top && (
        <p className="mt-2 max-w-[60ch] text-[0.9375rem] text-ink-muted">
          Mi recomendación principal es <strong className="font-semibold text-ink">{top}</strong>. En el informe verás
          las alternativas, qué ganas con cada una, su ubicación y su impacto social.
        </p>
      )}
      {facts.length > 0 && (
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 border-t border-rule pt-3 text-sm">
          {facts.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="folio pt-0.5 text-ink-subtle">{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      )}
      <Button className="mt-5" arrow onClick={onOpen}>
        Ver sugerencia completa
      </Button>
    </section>
  );
}
