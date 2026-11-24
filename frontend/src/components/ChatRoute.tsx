"use client";

import { useSearchParams } from "next/navigation";
import { useRef } from "react";
import { Chat, type Coverage } from "./Chat";

/**
 * Elige qué conversación mostrar según la URL (SCRUM-142):
 * - ?c=<id> abre una conversación guardada (barra lateral);
 * - ?q=<texto> lanza una pregunta nueva;
 * - ?n=<marca> empieza de cero.
 * Cuando es el propio chat quien pone ?c= en la URL (al crear la conversación) no se vuelve a montar.
 */
export function ChatRoute({ coverage }: { coverage: Coverage }) {
  const params = useSearchParams();
  const own = useRef<Set<string>>(new Set());
  const c = params.get("c");
  const q = params.get("q")?.trim() ?? "";
  const n = params.get("n");
  const lastKey = useRef<string>("");

  let key: string;
  if (c && own.current.has(c)) key = lastKey.current;
  else key = c ? `c-${c}` : n ? `n-${n}` : `q-${q}`;
  lastKey.current = key;

  return (
    <Chat
      key={key}
      initialQuery={c ? "" : q}
      conversationId={c ?? undefined}
      coverage={coverage}
      onCreate={(id) => own.current.add(id)}
    />
  );
}
