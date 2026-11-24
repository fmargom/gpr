/**
 * Cliente del asistente (POST /chat). Los tipos reflejan backend/app/chat.py y backend/app/recommend.py.
 * Si /chat no existe en el backend (404/405), se responde con GET /search sobre el último mensaje.
 */
import { ApiError, apiBaseUrl, type MatchedLine, type SearchFacts, SearchResult, searchGroups, withTimeout } from "./api";
import type { ChatComparison, ChatIntent, Opportunity } from "@/types/domain";
import { MATCHED_FIELD_LABEL } from "./labels";

export type Affinity = "alta" | "media" | "baja";
export type ComponentKey =
  | "semantic"
  | "lexical"
  | "skills"
  | "location"
  | "activity"
  | "opportunity_available"
  | "capability_match";

/** Perfil estructurado que extrae el asistente (SCRUM-52). Lo que no se ha dicho es null o lista vacía. */
export interface Profile {
  interest_area: string | null;
  education: string | null;
  skills: string[];
  location: string | null;
  preferred_cities: string[];
  mobility: boolean | null;
  goal: string | null;
}

export interface CapabilityEvidence {
  capability_id: number;
  name: string;
  kind: "capability" | "service" | "technology" | "infrastructure" | "other";
  score: number;
  match: "lexical" | "semantic";
  source_url: string;
}

export interface Evidence {
  interest: string | null;
  lines: (MatchedLine & { match: "lexical" | "semantic" })[];
  /** Capacidades, servicios u oferta tecnológica del grupo que encajan (SCRUM-128). Ausente en respuestas antiguas. */
  capabilities?: CapabilityEvidence[];
  skills: { skill: string; matched: boolean; score: number; line: string | null }[];
  location: { city: string; preferred: boolean; mobility: boolean | null } | null;
  source_url: string;
}

export interface Recommendation extends Omit<SearchResult, "matched_fields" | keyof SearchFacts> {
  affinity: Affinity;
  explanation: string;
  tags: string[];
  matched_lines: MatchedLine[];
  /** Valor 0–1 de cada variable del ranking; null si no aplica al perfil. Ausente en respuestas antiguas. */
  components?: Record<ComponentKey, number | null>;
  /** Aportación de cada variable al score (suman el score). */
  contributions?: Partial<Record<ComponentKey, number>>;
  evidence?: Evidence;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface Source {
  n: number;
  group_id: number;
  group_name: string;
  university_code: string;
  url: string;
}

export type ProfileField = "interest" | "education" | "skills" | "location" | "goal";

/** Cuerpo de POST /report (SCRUM-84): el chat lo devuelve relleno cuando hay información suficiente. */
export interface ReportRequest {
  query: string;
  concepts: string[][];
  universities: string[] | null;
  profile: Profile;
  language: "es" | "ca" | "en";
}

/** Estado efectivo de la conversación tras aplicar los refinamientos (SCRUM-54): tema, filtros y perfil. */
export interface ConversationContext {
  topic: string | null;
  concepts: string[][];
  universities: string[];
  excluded_universities: string[];
  cities: string[];
  /** Universidades pedidas que no están en el catálogo (se ignoran). */
  unsupported_universities: string[];
  /** Se pidió un dato que no está en las fichas (p. ej. número de investigadores). */
  unavailable_data: boolean;
  profile: Profile | null;
}

/** Chips legibles del estado efectivo (tema, universidades, ciudades y exclusiones). */
export function contextChips(ctx: ConversationContext | null | undefined): string[] {
  if (!ctx) return [];
  return [
    ctx.topic && `Tema: ${ctx.topic}`,
    ctx.universities.length > 0 && `Solo: ${ctx.universities.join(", ")}`,
    ctx.excluded_universities.length > 0 && `Sin: ${ctx.excluded_universities.join(", ")}`,
    ctx.cities.length > 0 && `Ciudad: ${ctx.cities.join(" o ")}`,
  ].filter((c): c is string => Boolean(c));
}

export interface ChatResponse {
  reply: string;
  recommendations: Recommendation[];
  mode: "lexical" | "semantic" | "llm";
  /** Consulta que el backend ha usado para buscar (trazabilidad). */
  search_query?: string;
  /** Fuente oficial de cada recomendación; la respuesta las cita como [n]. */
  sources?: Source[];
  status?: "ok" | "no_results" | "off_topic";
  suggestions?: string[];
  profile?: Profile | null;
  missing_fields?: ProfileField[];
  report_ready?: boolean;
  report_request?: ReportRequest | null;
  /** Estado efectivo de la conversación (SCRUM-54). Ausente en respuestas antiguas. */
  context?: ConversationContext | null;
  /** Qué ha hecho el asistente con el último mensaje (SCRUM-122). Ausente en respuestas antiguas. */
  intent?: ChatIntent;
  comparison?: ChatComparison | null;
  opportunities?: Opportunity[];
  opportunities_note?: string | null;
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

/** Respuesta sin /chat: búsqueda sobre el último mensaje del usuario. */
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
