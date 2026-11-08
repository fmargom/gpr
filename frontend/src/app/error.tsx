"use client";

import { ErrorState } from "@/components/States";

/** Error genérico de cualquier página: nunca se queda en blanco. */
export default function AppError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <ErrorState
        title="No se ha podido cargar esta página"
        message="Ha ocurrido un error inesperado. Inténtalo de nuevo en unos segundos."
        onRetry={reset}
      />
    </div>
  );
}
