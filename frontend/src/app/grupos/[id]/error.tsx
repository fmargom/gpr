"use client";

import { ErrorState } from "@/components/States";

export default function GroupError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <ErrorState
        title="No se ha podido cargar el grupo"
        message="Ha fallado la conexión con la base de datos. Inténtalo de nuevo en unos segundos."
        onRetry={reset}
      />
    </div>
  );
}
