/**
 * Cliente del asistente (POST /chat, SCRUM-59). Contrato provisional acordado con el backend:
 *   request  {messages: [{role: "user" | "assistant", content}]}  (máx. 20, 1–2000 caracteres, el último del usuario)
 *   response {reply, recommendations: Recommendation[], mode: "lexical" | "semantic" | "llm"}
 * Mientras /chat no esté desplegado (404/405), se responde con GET /search sobre el último mensaje.
 */
import { ApiError, apiBaseUrl, type MatchedLine, type SearchResult, searchGroups, withTimeout } from "./api";
import { MATCHED_FIELD_LABEL } from "./labels";

export type Affinity = "alta" | "media" | "baja";

export interface Recommendation extends Omit<SearchResult, "matched_fields"> {
  affinity: Affinity;
  explanation: string;
  tags: string[];
  matched_lines: MatchedLine[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatResponse {
  reply: string;
  recommendations: Recommendation[];
  mode: "lexical" | "semantic" | "llm";
  /** Consulta que el backend ha usado para buscar (trazabilidad). */
  search_query?: string;
}

export const MAX_MESSAGES = 20;
export const MAX_CHARS = 2000;

export async function sendChat(messages: ChatMessage[], signal?: AbortSignal): Promise<ChatResponse> {
  const body = JSON.stringify({ messages: messages.slice(-MAX_MESSAGES) });
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      signal: withTimeout(signal),
      cache: "no-store",
    });
  } catch (err) {
    if (err instanceof ApiError || signal?.aborted) throw err;
    if (err instanceof DOMException && err.name === "TimeoutError")
      throw new ApiError("El asistente está tardando demasiado en responder. Inténtalo de nuevo.");
    throw new ApiError("No se ha podido contactar con el asistente");
  }
  if (res.status === 404 || res.status === 405) return searchFallback(messages, signal);
  if (!res.ok) {
    const msg =
      res.status === 503
        ? "El asistente no está disponible en este momento"
        : res.status === 422
          ? "El mensaje no es válido (entre 1 y 2000 caracteres)"
          : `Error del asistente (${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return (await res.json()) as ChatResponse;
}

/** Respuesta provisional sin /chat: búsqueda léxica sobre el último mensaje del usuario. */
async function searchFallback(messages: ChatMessage[], signal?: AbortSignal): Promise<ChatResponse> {
  const last =
    [...messages]
      .reverse()
      .find((m) => m.role === "user")
      ?.content.trim() ?? "";
  const data = await searchGroups({ q: last.slice(0, 200), limit: 5 }, signal);
  const recommendations = data.results.map((r) => toRecommendation(r, data.results[0]?.score ?? 1));
  const reply =
    recommendations.length === 0
      ? "No he encontrado grupos que encajen con lo que describes. Prueba con otras palabras o con un tema más general."
      : `He encontrado ${data.total} ${data.total === 1 ? "grupo que encaja" : "grupos que encajan"} con «${last}». Estos son los más relevantes:`;
  return { reply, recommendations, mode: "lexical", search_query: last };
}

export function affinityFromScore(score: number, top: number): Affinity {
  const ratio = top > 0 ? score / top : 0;
  return ratio >= 0.66 ? "alta" : ratio >= 0.33 ? "media" : "baja";
}

function toRecommendation(r: SearchResult, top: number): Recommendation {
  const { matched_fields, ...rest } = r;
  const fields = matched_fields.map((f) => MATCHED_FIELD_LABEL[f] ?? f);
  const explanation =
    r.matched_lines.length > 0
      ? `Trabaja en ${r.matched_lines
          .slice(0, 2)
          .map((l) => `«${l.name}»`)
          .join(" y ")}.`
      : fields.length > 0
        ? `Tu consulta coincide con su ${fields.join(", ")}.`
        : "Coincide con tu consulta.";
  return {
    ...rest,
    affinity: affinityFromScore(r.score, top),
    explanation,
    tags: r.matched_lines.slice(0, 3).map((l) => l.name),
  };
}
