// SCRUM-142: historial local de conversaciones del asistente (localStorage, solo en este navegador).
// La barra lateral lo lista y el chat lo lee y escribe; un evento de ventana avisa de los cambios.

export type StoredConversation<T = unknown> = {
  id: string;
  title: string;
  updatedAt: number;
  turns: T[];
};

const KEY = "investigaes-conversations";
const MAX = 30;
export const HISTORY_EVENT = "investigaes:history";

function read<T>(): StoredConversation<T>[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as StoredConversation<T>[]) : [];
  } catch {
    return [];
  }
}

function write<T>(items: StoredConversation<T>[]) {
  try {
    localStorage.setItem(KEY, JSON.stringify(items.slice(0, MAX)));
  } catch {
    // Sin almacenamiento (modo privado o cuota): el historial solo dura la sesión.
  }
  window.dispatchEvent(new Event(HISTORY_EVENT));
}

export function listConversations(): Pick<StoredConversation, "id" | "title" | "updatedAt">[] {
  return read()
    .sort((a, b) => b.updatedAt - a.updatedAt)
    .map(({ id, title, updatedAt }) => ({ id, title, updatedAt }));
}

export function getConversation<T>(id: string): StoredConversation<T> | null {
  return read<T>().find((c) => c.id === id) ?? null;
}

export function saveConversation<T>(conv: StoredConversation<T>) {
  const rest = read<T>().filter((c) => c.id !== conv.id);
  write([{ ...conv, updatedAt: Date.now() }, ...rest]);
}

export function deleteConversation(id: string) {
  write(read().filter((c) => c.id !== id));
}

export function newConversationId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID().slice(0, 8)
    : Math.random().toString(36).slice(2, 10);
}

/** Título corto a partir de la primera pregunta. */
export function titleFrom(text: string): string {
  const t = text.trim().replace(/\s+/g, " ");
  return t.length > 60 ? `${t.slice(0, 57)}…` : t;
}
