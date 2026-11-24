// SCRUM-115: navegación principal y marca, compartidas por Header (cliente) y Footer (servidor).
// Universidades y Comparar están en curso (SCRUM-116/117).
export const NAV = [
  { href: "/explorar", label: "Explorar", n: "I" },
  { href: "/chat", label: "Asistente", n: "II" },
  { href: "/universidades", label: "Universidades", n: "III" },
  { href: "/comparar", label: "Comparar", n: "IV" },
] as const;

/**
 * Isotipo InvestigaES (SCRUM-139): una lámina de cianotipia. Placa azul de Prusia con un brote en
 * negativo (papel) y un punto de minio en el ápice: la pregunta que germina.
 */
export function Mark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 32" className={className} fill="none" strokeLinecap="round" strokeLinejoin="round">
      <rect x=".5" y=".5" width="23" height="31" rx="1" className="fill-prussian" />
      <path d="M12 27V12" className="stroke-paper" strokeWidth="1.3" />
      <path d="M12 20.5c-4.6-.4-6.9-3.8-6.9-7.6 4.2 0 6.9 3 6.9 7.6Z" className="stroke-paper" strokeWidth="1.1" />
      <path d="M12 16.2c3.4-.4 5.6-3 5.6-6-3.4 0-5.6 2.4-5.6 6Z" className="stroke-paper" strokeWidth="1.1" />
      <circle cx="12" cy="7" r="2.1" className="fill-minium" />
      <path d="M5 27h14" className="stroke-paper" strokeWidth=".8" strokeDasharray="1 2.2" />
    </svg>
  );
}

/** Logotipo: «Investiga» en Fraunces ligera + «ES» en mono, como un código de catálogo en minio. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={className}>
      <span className="font-display font-light tracking-[-0.025em] [font-variation-settings:'opsz'_72,'SOFT'_50]">
        Investiga
      </span>
      <span className="ml-[0.08em] align-[0.42em] font-mono text-[0.42em] font-medium tracking-[0.06em] text-minium">
        ES
      </span>
    </span>
  );
}
