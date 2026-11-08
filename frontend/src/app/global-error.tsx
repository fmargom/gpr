"use client";

/** Último recurso si falla el propio layout. Sin dependencias de estilos del layout. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="es">
      <body style={{ fontFamily: "system-ui, sans-serif", padding: "4rem 1rem", textAlign: "center" }}>
        <h1 style={{ fontSize: "1.5rem", fontWeight: 700 }}>Algo ha fallado</h1>
        <p style={{ marginTop: "0.75rem", color: "#555" }}>No se ha podido cargar la aplicación.</p>
        <button
          type="button"
          onClick={reset}
          style={{ marginTop: "1.5rem", padding: "0.5rem 1rem", border: "1px solid #ccc", borderRadius: 6 }}
        >
          Reintentar
        </button>
      </body>
    </html>
  );
}
