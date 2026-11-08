import type { Metadata } from "next";
import { Chat } from "@/components/Chat";

export const metadata: Metadata = { title: "Asistente" };

// SCRUM-63: asistente conversacional con tarjetas de recomendación (POST /chat, SCRUM-59).
export default async function ChatPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = (await searchParams).q?.trim() ?? "";
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-bold text-ink">Asistente de investigación</h1>
      <p className="mt-1 text-sm text-muted">
        Describe tu idea y te recomiendo grupos de investigación, con su nivel de afinidad y enlace a la fuente oficial.
      </p>
      <div className="mt-6">
        <Chat initialQuery={q} />
      </div>
    </div>
  );
}
