"use client";

import {
  ArrowUp,
  Building2,
  Compass,
  Download,
  FileText,
  GraduationCap,
  MoreHorizontal,
  Printer,
  RotateCcw,
  Search,
  Square,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Skeleton, Tag } from "@/components/ui";
import { type ChatMessage, type ChatResponse, contextChips, MAX_CHARS, type Profile, type ReportRequest } from "@/lib/chat";
import { getConversation, newConversationId, saveConversation, titleFrom } from "@/lib/conversations";
import { getPending, type PendingResult, startChat, stopChat } from "@/lib/pendingChats";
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
      /** report_request aunque el asistente no lo marque como listo (para el menú «Informe»). */
      fallbackRequest?: ChatResponse["report_request"];
      profile?: Profile | null;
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

function toAssistantTurn(res: ChatResponse): Turn {
  return {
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
    fallbackRequest: res.report_request ?? null,
    profile: res.profile ?? null,
  };
}

const EMPTY_PROFILE: Profile = {
  interest_area: null,
  education: null,
  skills: [],
  location: null,
  preferred_cities: [],
  mobility: null,
  goal: null,
};

/**
 * Petición de informe para el menú: la que el asistente marcó como lista o, si no la hay, una construida con el
 * estado de la conversación (tema, filtros y perfil) en cuanto ha habido algún grupo recomendado.
 */
function bestReportRequest(turns: Turn[]): ReportRequest | null {
  for (let i = turns.length - 1; i >= 0; i--) {
    const t = turns[i];
    if (t.role === "assistant") {
      const req = t.reportRequest || t.fallbackRequest;
      if (req) return req;
    }
  }
  for (let i = turns.length - 1; i >= 0; i--) {
    const t = turns[i];
    if (t.role !== "assistant" || t.recommendations.length === 0) continue;
    const ctx = t.context;
    const profile = ctx?.profile ?? t.profile ?? EMPTY_PROFILE;
    const query = (profile.interest_area || ctx?.topic || t.searchQuery || lastUserText(turns, i)).trim().slice(0, 400);
    if (query.length < 2) continue;
    return {
      query,
      concepts: ctx?.concepts ?? [],
      universities: ctx && ctx.universities.length > 0 ? ctx.universities : null,
      profile,
      language: "es",
    };
  }
  return null;
}

/** La conversación en Markdown, para descargarla. */
function conversationMarkdown(turns: Turn[]): string {
  const out = ["# Conversación con el asistente", ""];
  for (const t of turns) {
    if (t.role === "user") {
      out.push(`**Tú:** ${t.content}`, "");
      continue;
    }
    out.push(`**Asistente:** ${t.content}`, "");
    t.recommendations.forEach((r, k) =>
      out.push(`${k + 1}. ${r.group_name} (${r.university_code})${r.official_url ? ` — ${r.official_url}` : ""}`),
    );
    if (t.recommendations.length) out.push("");
  }
  return out.join("\n");
}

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
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const idRef = useRef<string>(conversationId ?? "");
  const started = useRef(false);
  const router = useRouter();

  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  /** Se engancha a una petición: nueva, o pendiente de antes de cambiar de conversación. */
  async function follow(history: Turn[], promise: Promise<PendingResult>) {
    setStatus({ kind: "loading", slow: false });
    const slowTimer = setTimeout(() => setStatus((s) => (s.kind === "loading" ? { ...s, slow: true } : s)), SLOW_MS);
    const r = await promise;
    clearTimeout(slowTimer);
    if (!mounted.current) return;
    if (r.ok) {
      setTurns([...history, toAssistantTurn(r.res)]);
      setStatus({ kind: "idle" });
    } else if (r.aborted) setStatus({ kind: "idle" });
    else setStatus({ kind: "error", message: r.message });
  }

  function ask(history: Turn[]) {
    const id = idRef.current;
    const messages: ChatMessage[] = history.map(({ role, content }) => ({ role, content }));
    // La petición no se cancela al cambiar de conversación: si el chat ya no está montado, la respuesta se
    // guarda directamente en el historial local y aparece al volver.
    const promise = startChat(id, messages, (r) => {
      if (!r.ok || mounted.current) return;
      const first = history.find((t) => t.role === "user");
      if (!first) return;
      saveConversation({
        id,
        title: titleFrom(first.content),
        updatedAt: Date.now(),
        turns: [...history, toAssistantTurn(r.res)],
      });
    });
    void follow(history, promise);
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
    stopChat(idRef.current);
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
        const p = getPending(conversationId);
        if (p) void follow(saved.turns, p);
        return;
      }
    }
    if (initialQuery.trim()) send(initialQuery);
    else inputRef.current?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
  const reportReq = bestReportRequest(turns);
  // El aviso del informe se queda en el último turno que lo trae (antes desaparecía al seguir preguntando).
  let ctaIndex = -1;
  turns.forEach((t, i) => {
    if (t.role === "assistant" && t.reportRequest) ctaIndex = i;
  });

  function openReport(req: ReportRequest | null, print = false) {
    if (!req) return;
    saveReportRequest(req);
    router.push(print ? "/informe?imprimir=1" : "/informe");
  }

  function downloadConversation() {
    const blob = new Blob([conversationMarkdown(turns)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `conversacion-${idRef.current || "asistente"}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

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
      <div className="sticky top-0 z-10 bg-gradient-to-b from-paper from-60% to-transparent">
        <div className="mx-auto flex w-full max-w-3xl justify-end px-4 pt-3 pb-2">
          <ChatMenu
            canReport={!!reportReq && !loading}
            onOpen={() => openReport(reportReq)}
            onPrint={() => openReport(reportReq, true)}
            onDownload={downloadConversation}
          />
        </div>
      </div>
      <div aria-live="polite" aria-busy={loading} className="mx-auto w-full max-w-3xl flex-1 px-4 pt-2 pb-6 sm:pt-4">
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

                  {t.reportRequest && i === ctaIndex && (
                    <ReportCta
                      profile={t.reportRequest.profile}
                      top={t.recommendations[0]?.group_name}
                      onOpen={() => openReport(t.reportRequest!)}
                      onPrint={() => openReport(t.reportRequest!, true)}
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
                <p className="text-sm text-ink-subtle">Preparando la respuesta…</p>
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
function ReportCta({
  profile,
  top,
  onOpen,
  onPrint,
}: {
  profile: Profile;
  top?: string;
  onOpen: () => void;
  onPrint: () => void;
}) {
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
          <div className="mt-4 flex flex-wrap gap-2">
            <Button size="sm" arrow onClick={onOpen}>
              Ver informe completo
            </Button>
            <Button size="sm" variant="quiet" onClick={onPrint}>
              <Printer aria-hidden className="size-3.5" />
              Guardar en PDF
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Menú de la conversación: ver o guardar el informe en cualquier momento y descargar la conversación. */
function ChatMenu({
  canReport,
  onOpen,
  onPrint,
  onDownload,
}: {
  canReport: boolean;
  onOpen: () => void;
  onPrint: () => void;
  onDownload: () => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  const item =
    "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-ink hover:bg-paper-deep disabled:cursor-not-allowed disabled:opacity-45";
  const run = (fn: () => void) => () => {
    setOpen(false);
    fn();
  };
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="inline-flex min-h-8 items-center gap-1.5 rounded-lg border border-rule bg-paper px-3 text-sm text-ink-muted transition-colors hover:border-rule-strong hover:text-ink"
      >
        <FileText aria-hidden className="size-3.5" />
        Informe
        <MoreHorizontal aria-hidden className="size-3.5" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 mt-1 w-64 rounded-xl border border-rule bg-paper p-1 shadow-[var(--shadow-pop)]">
          <button type="button" role="menuitem" className={item} disabled={!canReport} onClick={run(onOpen)}>
            <FileText aria-hidden className="size-4 text-ink-subtle" />
            Ver informe
          </button>
          <button type="button" role="menuitem" className={item} disabled={!canReport} onClick={run(onPrint)}>
            <Printer aria-hidden className="size-4 text-ink-subtle" />
            Guardar informe en PDF
          </button>
          <button type="button" role="menuitem" className={item} onClick={run(onDownload)}>
            <Download aria-hidden className="size-4 text-ink-subtle" />
            Descargar conversación
          </button>
          {!canReport && (
            <p className="px-3 pt-1 pb-2 text-xs text-ink-subtle">
              El informe estará disponible cuando el asistente te haya recomendado algún grupo.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
