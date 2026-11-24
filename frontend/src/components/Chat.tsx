"use client";

import { ArrowUp, Building2, Compass, FileText, GraduationCap, RotateCcw, Search, Square } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Skeleton, Tag } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { type ChatMessage, type ChatResponse, contextChips, MAX_CHARS, type Profile, sendChat } from "@/lib/chat";
import { getConversation, newConversationId, saveConversation, titleFrom } from "@/lib/conversations";
import { saveReportRequest } from "@/lib/report";
import { Mark } from "./Brand";
import { FieldNote, stripStructured } from "./chat/FieldNote";
import { LightTable } from "./chat/LightTable";
import { OpportunitySlips } from "./chat/OpportunitySlips";
import { FeedbackButtons } from "./FeedbackButtons";
import { RecommendationCard } from "./RecommendationCard";

/** Pasado este tiempo se avisa de que el backend puede estar arrancando (plan gratuito de Render). */
const SLOW_MS = 4000;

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

export type Coverage = { universities: number; groups: number; opportunities: number | null } | null;

/** Puntos de partida: cada uno es una pregunta real que el asistente sabe resolver. */
const STARTERS = [
  {
    icon: Search,
    title: "Encontrar grupos",
    prompt: "Quiero hacer un doctorado en visión por computador aplicada a la agricultura",
  },
  {
    icon: GraduationCap,
    title: "Buscar oportunidades",
    prompt: "¿Qué contratos predoctorales o becas hay abiertos en inteligencia artificial?",
  },
  {
    icon: Building2,
    title: "Comparar universidades",
    prompt: "Compara la UPV y la UC3M en robótica",
  },
  {
    icon: Compass,
    title: "Orientarme",
    prompt: "Soy ingeniera química, me interesa el cambio climático y prefiero Valencia o Madrid",
  },
];

/** Texto de la última consulta del usuario antes del turno `i` (para el feedback). */
function lastUserText(turns: Turn[], i: number): string {
  for (let j = i - 1; j >= 0; j--) if (turns[j].role === "user") return turns[j].content;
  return "";
}

/**
 * Asistente (SCRUM-142): la pieza central del producto. Hilo centrado estilo asistente, compositor fijo abajo
 * y conversaciones guardadas en este navegador (barra lateral).
 */
export function Chat({
  initialQuery = "",
  conversationId,
  coverage = null,
  onCreate,
}: {
  initialQuery?: string;
  conversationId?: string;
  coverage?: Coverage;
  /** Avisa de que el chat ha creado una conversación nueva (y ha puesto ?c= en la URL). */
  onCreate?: (id: string) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const ctrlRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const idRef = useRef<string>(conversationId ?? "");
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
    if (!idRef.current) {
      idRef.current = newConversationId();
      onCreate?.(idRef.current);
      // La URL refleja la conversación para poder volver a ella (sin recargar la página).
      window.history.replaceState(null, "", `/?c=${idRef.current}`);
    }
    const history: Turn[] = [...turns, { role: "user", content }];
    setTurns(history);
    setDraft("");
    void ask(history);
  }

  function stop() {
    ctrlRef.current?.abort();
    setStatus({ kind: "idle" });
  }

  // Al entrar: conversación guardada (?c=) o consulta inicial (?q=).
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    if (conversationId) {
      const saved = getConversation<Turn>(conversationId);
      if (saved) {
        setTurns(saved.turns);
        return;
      }
    }
    if (initialQuery.trim()) send(initialQuery);
    else inputRef.current?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => () => ctrlRef.current?.abort(), []);

  // Guarda la conversación en el historial local cada vez que cambia.
  useEffect(() => {
    const first = turns.find((t) => t.role === "user");
    if (!idRef.current || !first) return;
    saveConversation({ id: idRef.current, title: titleFrom(first.content), updatedAt: Date.now(), turns });
  }, [turns]);

  useEffect(() => {
    if (turns.length === 0 && status.kind === "idle") return;
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    endRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [turns, status.kind]);

  const from = idRef.current ? `/?c=${idRef.current}` : "/";
  const loading = status.kind === "loading";
  const empty = turns.length === 0 && status.kind === "idle";

  const composer = (
    <Composer
      inputRef={inputRef}
      draft={draft}
      setDraft={setDraft}
      loading={loading}
      onSend={() => send(draft)}
      onStop={stop}
      big={empty}
    />
  );

  if (empty) {
    return (
      <div className="mx-auto flex min-h-[calc(100dvh-3.5rem)] w-full max-w-3xl flex-col justify-center px-4 py-10 lg:min-h-dvh">
        <div className="text-center">
          <Mark className="mx-auto size-10" />
          <h1 className="mt-5 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">¿Qué te gustaría investigar?</h1>
          <p className="mx-auto mt-3 max-w-[52ch] text-[0.9375rem] leading-relaxed text-ink-muted">
            Cuéntame tu tema, tu formación o la ciudad que prefieres. Te recomiendo grupos de investigación reales, te
            explico por qué encajan y te enseño las oportunidades abiertas, siempre con su fuente oficial.
          </p>
        </div>

        <div className="mt-8">{composer}</div>

        <ul className="mt-4 grid gap-2 sm:grid-cols-2" aria-label="Ejemplos para empezar">
          {STARTERS.map(({ icon: Icon, title, prompt }) => (
            <li key={title}>
              <button
                type="button"
                onClick={() => send(prompt)}
                className="group/s flex h-full w-full items-start gap-3 rounded-xl border border-rule bg-paper p-3.5 text-left transition-colors hover:border-rule-strong hover:bg-paper-deep"
              >
                <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-subtle group-hover/s:text-prussian" />
                <span>
                  <span className="block text-sm font-medium text-ink">{title}</span>
                  <span className="mt-0.5 block text-sm leading-snug text-ink-subtle">{prompt}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>

        {coverage && (
          <p className="mt-8 text-center text-sm text-ink-subtle">
            Datos de{" "}
            <Link href="/universidades" className="font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
              {coverage.universities} universidades
            </Link>{" "}
            ·{" "}
            <Link href="/explorar" className="font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
              <span className="tabular">{coverage.groups.toLocaleString("es-ES")}</span> grupos
            </Link>
            {coverage.opportunities != null && (
              <>
                {" "}· <span className="tabular font-medium text-ink">{coverage.opportunities}</span> oportunidades abiertas
              </>
            )}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="flex min-h-[calc(100dvh-3.5rem)] flex-col lg:min-h-dvh">
      <div aria-live="polite" aria-busy={loading} className="mx-auto w-full max-w-3xl flex-1 px-4 pt-8 pb-6 sm:pt-10">
        <div className="space-y-8">
          {turns.map((t, i) => {
            if (t.role === "user") {
              return (
                <div key={i} className="flex justify-end">
                  <p className="max-w-[85%] rounded-2xl rounded-br-md bg-paper-deep px-4 py-2.5 text-[0.9375rem] leading-relaxed break-words whitespace-pre-wrap text-ink">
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
              <div key={i} className="flex gap-3 sm:gap-4">
                <Mark className="mt-0.5 size-7 shrink-0" />
                <div className="min-w-0 flex-1 space-y-4">
                  {(t.status === "no_results" || t.status === "off_topic" || t.mode === "lexical") && (
                    <div className="flex flex-wrap gap-1.5">
                      {t.status === "no_results" && <Tag tone="oxide">Sin grupos que encajen</Tag>}
                      {t.status === "off_topic" && <Tag tone="oxide">Fuera de tema</Tag>}
                      {t.mode === "lexical" && (
                        <Tag title="Sin modelo de lenguaje: búsqueda directa y respuesta con plantilla">Modo básico</Tag>
                      )}
                    </div>
                  )}
                  {body && <FieldNote text={body} sources={t.sources} />}

                  {chips.length > 0 && (
                    <ul aria-label="Filtros de la conversación" className="flex flex-wrap gap-1.5">
                      {chips.map((c) => (
                        <li key={c}>
                          <Tag tone="prussian">{c}</Tag>
                        </li>
                      ))}
                    </ul>
                  )}

                  {t.comparison && t.comparison.items.length > 0 && <LightTable comparison={t.comparison} />}

                  {t.recommendations.length > 0 && (
                    <ol aria-label="Grupos recomendados" className="space-y-3">
                      {t.recommendations.map((r, k) => (
                        <li key={r.group_id}>
                          <RecommendationCard rec={r} n={k + 1} from={from} openBreakdown={false} />
                          <FeedbackButtons
                            className="mt-1.5 justify-end"
                            query={t.searchQuery || lastUserText(turns, i)}
                            groupId={r.group_id}
                          />
                        </li>
                      ))}
                    </ol>
                  )}

                  {opps.length > 0 && <OpportunitySlips items={opps} note={t.opportunitiesNote} />}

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

                  {isLast && t.suggestions && t.suggestions.length > 0 && (
                    <ul aria-label="Sugerencias" className="flex flex-wrap gap-2">
                      {t.suggestions.map((sug) => (
                        <li key={sug}>
                          <button
                            type="button"
                            onClick={() => send(sug)}
                            disabled={loading}
                            className="inline-flex min-h-8 items-center rounded-full border border-rule bg-paper px-3 text-sm text-ink-muted transition-colors hover:border-rule-strong hover:text-ink disabled:opacity-45"
                          >
                            {sug}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}

                  {t.searchQuery && (
                    <details className="text-xs text-ink-subtle">
                      <summary className="cursor-pointer select-none hover:text-ink">Ver la búsqueda realizada</summary>
                      <p className="mt-1 font-mono break-words">{t.searchQuery}</p>
                    </details>
                  )}
                </div>
              </div>
            );
          })}

          {loading && (
            <div className="flex gap-3 sm:gap-4" role="status">
              <Mark className="mt-0.5 size-7 shrink-0 animate-pulse" />
              <div className="flex-1 space-y-3 pt-1">
                <p className="text-sm text-ink-subtle">Buscando grupos que encajen contigo…</p>
                <Skeleton className="h-3 w-4/5" />
                <Skeleton className="h-3 w-3/5" />
                <Skeleton className="h-24 w-full rounded-xl" />
                {status.slow && (
                  <p className="text-sm text-ink-muted">
                    El servidor se está despertando; la primera respuesta puede tardar hasta un minuto.
                  </p>
                )}
              </div>
            </div>
          )}

          {status.kind === "error" && (
            <div role="alert" className="ml-10 rounded-xl border border-oxide/40 bg-oxide-wash p-4 sm:ml-11">
              <p className="text-sm font-medium text-oxide">No he podido responder</p>
              <p className="mt-1 text-sm text-ink-muted">{status.message}</p>
              <Button variant="ink" size="sm" className="mt-3" onClick={() => void ask(turns)}>
                <RotateCcw aria-hidden className="size-3.5" />
                Reintentar
              </Button>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <div className="sticky bottom-0 z-10 bg-gradient-to-t from-paper from-70% to-transparent pt-4">
        <div className="mx-auto w-full max-w-3xl px-4 pb-4">
          {composer}
          <p className="mt-2 text-center text-xs text-ink-subtle">
            El orden lo decide el recomendador, no el modelo de lenguaje. Comprueba siempre la fuente oficial.
          </p>
        </div>
      </div>
    </div>
  );
}

function Composer({
  inputRef,
  draft,
  setDraft,
  loading,
  onSend,
  onStop,
  big,
}: {
  inputRef: React.RefObject<HTMLTextAreaElement | null>;
  draft: string;
  setDraft: (v: string) => void;
  loading: boolean;
  onSend: () => void;
  onStop: () => void;
  big: boolean;
}) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSend();
      }}
      className="rounded-2xl border border-rule-strong bg-paper shadow-[var(--shadow-pop)] transition-colors focus-within:border-ink-subtle"
    >
      <label htmlFor="chat-input" className="sr-only">
        Escribe tu pregunta
      </label>
      <textarea
        id="chat-input"
        ref={inputRef}
        rows={big ? 2 : 1}
        value={draft}
        maxLength={MAX_CHARS}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            onSend();
          }
        }}
        placeholder="Describe tu tema de investigación…"
        className="field-sizing-content block max-h-48 min-h-12 w-full resize-none bg-transparent px-4 pt-3.5 pb-1 text-[0.9375rem] text-ink outline-none placeholder:text-ink-subtle focus-visible:outline-none"
      />
      <div className="flex items-center justify-between gap-3 px-3 pb-3">
        <span className="tabular pl-1 text-xs text-ink-subtle" aria-hidden>
          {draft.length > MAX_CHARS * 0.8 ? `${draft.length}/${MAX_CHARS}` : "Intro para enviar · Mayús+Intro, nueva línea"}
        </span>
        {loading ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Detener"
            className="inline-flex size-8 items-center justify-center rounded-lg bg-ink text-paper hover:bg-minium-ink"
          >
            <Square aria-hidden className="size-3 fill-current" />
          </button>
        ) : (
          <button
            type="submit"
            aria-label="Enviar"
            disabled={!draft.trim()}
            className="inline-flex size-8 items-center justify-center rounded-lg bg-ink text-paper transition-opacity hover:bg-minium-ink disabled:opacity-25"
          >
            <ArrowUp aria-hidden className="size-4" />
          </button>
        )}
      </div>
    </form>
  );
}

/** Resumen de la recomendación y CTA al informe (SCRUM-85): la acción principal de la vista. */
function ReportCta({ profile, top, onOpen }: { profile: Profile; top?: string; onOpen: () => void }) {
  const facts = [
    profile.interest_area && ["Interés", profile.interest_area],
    profile.education && ["Formación", profile.education],
    profile.skills.length > 0 && ["Habilidades", profile.skills.join(", ")],
    (profile.location || profile.preferred_cities.length > 0) && [
      "Ubicación",
      `${profile.preferred_cities.join(" o ") || profile.location}${
        profile.mobility === true ? " (con movilidad)" : profile.mobility === false ? " (sin movilidad)" : ""
      }`,
    ],
    profile.goal && ["Objetivo", profile.goal],
  ].filter(Boolean) as [string, string][];
  return (
    <section aria-label="Informe completo" className="rounded-xl border border-prussian/30 bg-prussian-wash/60 p-4 sm:p-5">
      <div className="flex items-start gap-3">
        <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-lg bg-paper text-prussian shadow-[var(--shadow-card)]">
          <FileText aria-hidden className="size-[18px]" />
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-ink">Tu informe personalizado está listo</h3>
          {top && (
            <p className="mt-1 text-sm leading-relaxed text-ink-muted">
              Recomendación principal: <strong className="font-medium text-ink">{top}</strong>. Incluye las alternativas,
              qué ganas con cada una, dónde están y las oportunidades abiertas.
            </p>
          )}
          {facts.length > 0 && (
            <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
              {facts.map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-ink-subtle">{k}</dt>
                  <dd className="text-ink">{v}</dd>
                </div>
              ))}
            </dl>
          )}
          <Button className="mt-4" size="sm" arrow onClick={onOpen}>
            Ver informe completo
          </Button>
        </div>
      </div>
    </section>
  );
}
