import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Asistente" };

// Pantalla de chat: se implementa en SCRUM-63 (necesita POST /chat, SCRUM-59). Mientras tanto, la consulta
// se redirige al explorador para no dejar al usuario sin resultados.
export default async function ChatPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = (await searchParams).q?.trim();
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 text-center">
      <h1 className="text-2xl font-bold text-ink">Asistente de investigación</h1>
      <p className="mt-3 text-muted">
        Pronto podrás describir tu idea en una conversación y recibir recomendaciones explicadas de grupos de
        investigación. Mientras tanto, usa el explorador.
      </p>
      <Link
        href={q ? `/explorar?${new URLSearchParams({ q })}` : "/explorar"}
        className="mt-6 inline-block rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-strong"
      >
        {q ? `Ver resultados para «${q}»` : "Ir al explorador"}
      </Link>
    </div>
  );
}
