"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

/** Caja "¿Qué te gustaría investigar?". Envía al explorador con ?q=. */
export function SearchBox({
  initialQuery = "",
  size = "lg",
  autoFocus = false,
}: {
  initialQuery?: string;
  size?: "lg" | "md";
  autoFocus?: boolean;
}) {
  const router = useRouter();
  const [q, setQ] = useState(initialQuery);
  const trimmed = q.trim();
  const tooShort = trimmed.length > 0 && trimmed.length < 2;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (trimmed.length < 2) return;
    router.push(`/explorar?${new URLSearchParams({ q: trimmed })}`);
  }

  return (
    <form role="search" onSubmit={submit} className="w-full">
      <label htmlFor="q" className={size === "lg" ? "sr-only" : "mb-1 block text-sm font-medium text-ink"}>
        ¿Qué te gustaría investigar?
      </label>
      <div
        className={`flex w-full flex-col gap-2 rounded-xl border border-line bg-white p-2 shadow-sm focus-within:border-brand sm:flex-row ${
          size === "lg" ? "sm:p-2.5" : ""
        }`}
      >
        <input
          id="q"
          name="q"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={200}
          autoFocus={autoFocus}
          autoComplete="off"
          placeholder={size === "lg" ? "¿Qué te gustaría investigar? Ej.: visión por computador" : "Buscar…"}
          aria-invalid={tooShort}
          aria-describedby={tooShort ? "q-hint" : undefined}
          className={`min-w-0 flex-1 rounded-lg px-3 outline-none placeholder:text-subtle ${
            size === "lg" ? "py-3 text-base sm:text-lg" : "py-2 text-base"
          }`}
        />
        <button
          type="submit"
          disabled={trimmed.length < 2}
          className={`rounded-lg bg-brand font-medium text-white transition-colors hover:bg-brand-strong disabled:cursor-not-allowed disabled:opacity-50 ${
            size === "lg" ? "px-6 py-3" : "px-4 py-2"
          }`}
        >
          Buscar
        </button>
      </div>
      {tooShort && (
        <p id="q-hint" className="mt-1 text-sm text-subtle">
          Escribe al menos 2 caracteres.
        </p>
      )}
    </form>
  );
}
