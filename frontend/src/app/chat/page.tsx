import type { Metadata } from "next";
import { Chat } from "@/components/Chat";

export const metadata: Metadata = { title: "Asistente" };

// SCRUM-63 / SCRUM-116: asistente conversacional (POST /chat) como cuaderno de campo del herbario.
export default async function ChatPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = (await searchParams).q?.trim() ?? "";
  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-10 sm:px-8 sm:pt-14">
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-3">
          <p className="folio text-ink-subtle">Herbarium GPR · Asistente</p>
          <p className="mt-2 hidden max-w-[22ch] text-sm text-ink-muted lg:block">
            Cada recomendación cita su fuente oficial. El orden lo decide el recomendador, nunca el modelo de lenguaje.
          </p>
        </div>
        <div className="min-w-0 lg:col-span-9">
          <h1 className="max-w-[14ch] font-display text-display font-light tracking-[-0.03em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50]">
            Cuaderno del <em className="text-chlorophyll italic">conservador</em>
          </h1>
          <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
            Describe tu idea con tus palabras. Te propongo grupos como especímenes catalogados, con su afinidad,
            comparaciones y oportunidades abiertas.
          </p>
          <div className="mt-10">
            <Chat initialQuery={q} />
          </div>
        </div>
      </div>
    </div>
  );
}
