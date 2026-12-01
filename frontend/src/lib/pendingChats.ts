// Peticiones al asistente que siguen en curso aunque el usuario cambie de conversación.
// Viven en el módulo (no en el componente): al desmontar el chat no se cancelan, y cuando llega la respuesta
// se guarda en el historial local de esa conversación. Al volver, el chat se engancha a la petición pendiente.
import { ApiError } from "./api";
import { type ChatMessage, type ChatResponse, sendChat } from "./chat";

export type PendingResult = { ok: true; res: ChatResponse } | { ok: false; aborted: boolean; message: string };

type Pending = { ctrl: AbortController; promise: Promise<PendingResult> };

const pending = new Map<string, Pending>();
export const PENDING_EVENT = "investigaes:pending";

function notify() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(PENDING_EVENT));
}

/** Lanza la petición de la conversación `id` (cancela la anterior de esa misma conversación). */
export function startChat(
  id: string,
  messages: ChatMessage[],
  onDone: (r: PendingResult) => void,
): Promise<PendingResult> {
  pending.get(id)?.ctrl.abort();
  const ctrl = new AbortController();
  const promise: Promise<PendingResult> = sendChat(messages, ctrl.signal)
    .then((res): PendingResult => ({ ok: true, res }))
    .catch(
      (err): PendingResult => ({
        ok: false,
        aborted: ctrl.signal.aborted,
        message: err instanceof ApiError ? err.message : "Error inesperado",
      }),
    )
    .then((r) => {
      if (pending.get(id)?.ctrl === ctrl) pending.delete(id);
      onDone(r);
      notify();
      return r;
    });
  pending.set(id, { ctrl, promise });
  notify();
  return promise;
}

export function getPending(id: string): Promise<PendingResult> | null {
  return pending.get(id)?.promise ?? null;
}

export function isPending(id: string): boolean {
  return pending.has(id);
}

export function stopChat(id: string) {
  pending.get(id)?.ctrl.abort();
}
