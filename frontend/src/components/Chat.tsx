"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { type ChatMessage, type ChatResponse, MAX_CHARS, sendChat } from "@/lib/chat";
import { EXAMPLE_QUERIES } from "@/lib/labels";
import { RecommendationCard } from "./RecommendationCard";
import { ErrorState, Spinner } from "./States";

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
    };

type Status = { kind: "idle" } | { kind: "loading"; slow: boolean } | { kind: "error"; message: string };

export function Chat({ initialQuery = "" }: { initialQuery?: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const ctrlRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const started = useRef(false);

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
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, status.kind]);

  const from = `/chat`;

  return (
    <div className="flex flex-col gap-4">
      <div aria-live="polite" className="flex flex-col gap-4">
        {turns.length === 0 && status.kind === "idle" && (
          <div className="rounded-xl border border-dashed border-line bg-surface p-6 text-center">
            <p className="font-medium text-ink">Cuéntame qué te gustaría investigar</p>
            <p className="mt-1 text-sm text-muted">
              Describe tu tema con tus palabras y te recomiendo grupos de la UPV, la UV y la UC3M.
            </p>
            <ul className="mt-4 flex flex-wrap justify-center gap-2">
              {EXAMPLE_QUERIES.slice(0, 4).map((q) => (
                <li key={q}>
                  <button
                    type="button"
                    onClick={() => send(q)}
                    className="rounded-full border border-line bg-white px-3 py-1 text-sm text-ink hover:border-brand hover:text-brand"
                  >
                    {q}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {turns.map((t, i) =>
          t.role === "user" ? (
            <div key={i} className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-4 py-2.5 text-white">
              <p className="whitespace-pre-wrap break-words">{t.content}</p>
            </div>
          ) : (
            <div key={i} className="max-w-full">
              <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-surface px-4 py-2.5 text-ink">
                <p className="whitespace-pre-wrap break-words">
                  <RichText text={t.content} />
                </p>
              </div>
              {t.searchQuery && (
                <details className="mt-1 text-xs text-subtle">
                  <summary className="cursor-pointer select-none">Ver la búsqueda realizada</summary>
                  <p className="mt-1 break-words font-mono">{t.searchQuery}</p>
                </details>
              )}
              {t.recommendations.length > 0 && (
                <ol className="mt-3 grid gap-3 sm:grid-cols-2">
                  {t.recommendations.map((r) => (
                    <li key={r.group_id}>
                      <RecommendationCard rec={r} from={from} />
                    </li>
                  ))}
                </ol>
              )}
            </div>
          ),
        )}

        {status.kind === "loading" && (
          <div className="space-y-2">
            <Spinner label="Buscando grupos que encajen…" />
            {status.slow && (
              <p role="status" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
                El servidor está arrancando; la primera respuesta puede tardar hasta un minuto.
              </p>
            )}
          </div>
        )}
        {status.kind === "error" && (
          <ErrorState title="No he podido responder" message={status.message} onRetry={() => void ask(turns)} />
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(draft);
        }}
        className="sticky bottom-0 flex gap-2 rounded-xl border border-line bg-white p-2 shadow-sm focus-within:border-brand"
      >
        <label htmlFor="chat-input" className="sr-only">
          Tu mensaje
        </label>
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
          placeholder="Ej.: quiero hacer un doctorado sobre visión por computador aplicada a la agricultura"
          className="min-h-11 min-w-0 flex-1 resize-none rounded-lg px-3 py-2.5 outline-none placeholder:text-subtle"
        />
        <button
          type="submit"
          disabled={!draft.trim() || status.kind === "loading"}
          className="rounded-lg bg-brand px-4 py-2 font-medium text-white hover:bg-brand-strong disabled:cursor-not-allowed disabled:opacity-50"
        >
          Enviar
        </button>
      </form>
    </div>
  );
}

/** Muestra **negrita** de las respuestas del asistente sin interpretar HTML. */
function RichText({ text }: { text: string }) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? (
      <strong key={i} className="font-semibold">
        {part.slice(2, -2)}
      </strong>
    ) : (
      part
    ),
  );
}
