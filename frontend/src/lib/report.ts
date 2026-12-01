/**
 * Cliente del informe (POST /report, SCRUM-84). Los tipos reflejan el contrato de backend/app/report.py,
 * documentado en docs/desarrollo/informe-contrato.md (SCRUM-81).
 */
import { ApiError, apiBaseUrl, withTimeout } from "./api";
import type { ComponentKey, Profile, Recommendation, ReportRequest, Source } from "./chat";

export type ChartId = "affinity" | "tradeoff" | "map" | "sdg";
export type SectionId = "profile" | "recommendation" | "alternatives" | "location" | "impact" | "next_steps";

export interface Section {
  id: SectionId;
  title: string;
  body: string;
  chart: ChartId | null;
  sources: Source[];
  written_by: "llm" | "template";
}

type Scored = "components" | "contributions" | "evidence";

export interface Alternative extends Omit<Recommendation, Scored>, Required<Pick<Recommendation, Scored>> {
  n: number;
  n_lines: number;
  n_researchers: number | null;
  sdgs: { sdg: number; name: string; lines: number }[];
  criteria: Record<string, number | null>;
  criteria_display: Record<string, string>;
  pros: string[];
  cons: string[];
  tradeoff: string;
  retrieved_at: string | null;
  /** Publicaciones del grupo cercanas a la consulta (OpenAlex). */
  papers?: Paper[];
  /** Personas a las que dirigirse, de más a menos afines. */
  people?: Person[];
}

export interface Paper {
  title: string;
  year: number | null;
  venue: string | null;
  url: string | null;
  cited_by_count: number | null;
  relevant: boolean;
}

export interface Person {
  name: string;
  role: "director" | "member" | "collaborator" | null;
  position: string | null;
  profile_url: string | null;
  orcid: string | null;
  relevant_papers: number;
}

export interface AffinityChartData {
  weights_version: string;
  components: { key: ComponentKey; label: string; weight: number }[];
  groups: {
    n: number;
    group_id: number;
    label: string;
    university_code: string;
    score: number;
    affinity: string;
    contributions: Partial<Record<ComponentKey, number>>;
    components: Record<ComponentKey, number | null>;
  }[];
}

export interface TradeoffChartData {
  criteria: { key: string; label: string; description: string }[];
  series: {
    n: number;
    group_id: number;
    label: string;
    values: Record<string, number | null>;
    display: Record<string, string>;
  }[];
}

export interface MapChartData {
  universities: {
    code: string;
    name: string;
    city: string;
    latitude: number;
    longitude: number;
    preferred: boolean;
    groups: { n: number; group_id: number; group_name: string; score: number; affinity: string }[];
  }[];
}

export interface SdgChartData {
  goals: { sdg: number; name: string; groups: { n: number; group_id: number; lines: number }[] }[];
}

export interface Report {
  status: "ok" | "no_results";
  generated_at: string;
  language: string;
  title: string;
  summary: string;
  profile: Profile;
  sections: Section[];
  alternatives: Alternative[];
  charts: { affinity: AffinityChartData; tradeoff: TradeoffChartData; map: MapChartData; sdg: SdgChartData };
  sources: Source[];
  suggestions: string[];
  traceability: {
    search_query: string;
    candidates: number;
    ranking_mode: string;
    weights_version: string;
    weights: Record<string, number>;
    narrative: "llm" | "template" | "mixed";
  };
}

/** El chat guarda aquí la petición del informe; la vista /informe la lee (se conserva al recargar la pestaña). */
const STORAGE_KEY = "gpr-report-request";

export function saveReportRequest(req: ReportRequest): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(req));
  } catch {
    // Sin almacenamiento: la vista del informe mostrará el estado vacío.
  }
}

export function loadReportRequest(): ReportRequest | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as ReportRequest) : null;
  } catch {
    return null;
  }
}

export async function fetchReport(req: ReportRequest, signal?: AbortSignal): Promise<Report> {
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal: withTimeout(signal),
      cache: "no-store",
    });
  } catch (err) {
    if (err instanceof ApiError || signal?.aborted) throw err;
    if (err instanceof DOMException && err.name === "TimeoutError")
      throw new ApiError("El informe está tardando demasiado en generarse. Inténtalo de nuevo.");
    throw new ApiError("No se ha podido contactar con el servidor para generar el informe");
  }
  if (!res.ok) {
    const msg =
      res.status === 503
        ? "El servidor no está disponible en este momento"
        : res.status === 422
          ? "Los datos de la conversación no son válidos para generar el informe"
          : res.status === 404
            ? "El informe todavía no está disponible en este entorno"
            : `Error al generar el informe (${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return (await res.json()) as Report;
}
