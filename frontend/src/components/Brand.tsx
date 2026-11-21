// SCRUM-115: navegación principal y marca, compartidas por Header (cliente) y Footer (servidor).
// Universidades y Comparar están en curso (SCRUM-116/117).
export const NAV = [
  { href: "/explorar", label: "Explorar", n: "I" },
  { href: "/chat", label: "Asistente", n: "II" },
  { href: "/universidades", label: "Universidades", n: "III" },
  { href: "/comparar", label: "Comparar", n: "IV" },
] as const;

/** Marca: brote a tinta con una sola hoja clorofila. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 32" className={className} fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 30V9" stroke="currentColor" strokeWidth="1.25" />
      <path d="M12 18c-6-.5-9-5-9-10 5.5 0 9 4 9 10Z" stroke="currentColor" strokeWidth="1" />
      <path d="M12 13c4.5-.5 7.5-4 7.5-8-4.5 0-7.5 3.2-7.5 8Z" className="fill-chlorophyll/25 stroke-chlorophyll" strokeWidth="1" />
      <path d="M5 30h14" stroke="currentColor" strokeWidth=".8" strokeDasharray="1 2.5" />
    </svg>
  );
}
