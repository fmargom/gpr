"use client";

import { useState } from "react";
import { cn } from "@/components/ui/cn";
import { apiBaseUrl } from "@/lib/api";

/** Identificador aleatorio de la pestaña (no es un dato personal): solo agrupa los votos de una visita. */
const SESSION_KEY = "gpr-feedback-session";

function sessionHash(): string | undefined {
  try {
    let h = sessionStorage.getItem(SESSION_KEY);
    if (!h) {
      h = crypto.randomUUID().replace(/-/g, "");
      sessionStorage.setItem(SESSION_KEY, h);
    }
    return h;
  } catch {
    return undefined;
  }
}

type State = "idle" | "sending" | "sent" | "error";

/**
 * Valoración humana de una recomendación (SCRUM-129, REC-10). Discreta: dos botones de contorno en mono pequeño.
 * Se envía a POST /feedback sin datos personales; un voto por tarjeta.
 */
export function FeedbackButtons({
  query,
  groupId,
  weightsVersion,
  className,
}: {
  query: string;
  groupId: number;
  weightsVersion?: string;
  className?: string;
}) {
  const [state, setState] = useState<State>("idle");
  const [rating, setRating] = useState<1 | -1 | null>(null);

  async function vote(value: 1 | -1) {
    if (state === "sending" || state === "sent") return;
    setRating(value);
    setState("sending");
    try {
      const res = await fetch(`${apiBaseUrl()}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: query.slice(0, 500),
          group_id: groupId,
          rating: value,
          weights_version: weightsVersion,
          session_hash: sessionHash(),
        }),
        signal: AbortSignal.timeout(15_000),
      });
      setState(res.ok ? "sent" : "error");
    } catch {
      setState("error");
    }
  }

  const btn = (value: 1 | -1, glyph: string, label: string) => (
    <button
      type="button"
      onClick={() => vote(value)}
      disabled={state === "sending" || state === "sent"}
      aria-pressed={rating === value}
      aria-label={label}
      title={label}
      className={cn(
        "inline-flex h-7 min-w-7 items-center justify-center rounded-[var(--radius-plate)] border px-1.5 text-sm transition-colors duration-200",
        rating === value ? "border-chlorophyll bg-chlorophyll-wash" : "border-rule hover:border-ink",
        "disabled:cursor-default",
      )}
    >
      <span aria-hidden>{glyph}</span>
    </button>
  );

  if (!query.trim()) return null;
  return (
    <div className={cn("flex items-center gap-2 print:hidden", className)}>
      <span className="folio text-ink-subtle">¿Te encaja?</span>
      {btn(1, "👍", "Sí, esta recomendación me encaja")}
      {btn(-1, "👎", "No, esta recomendación no me encaja")}
      <span role="status" className="folio text-ink-subtle">
        {state === "sent" ? "Gracias" : state === "error" ? <span className="text-oxide">No se pudo enviar</span> : ""}
      </span>
    </div>
  );
}
