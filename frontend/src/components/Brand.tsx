import { Building2, Compass, GitCompareArrows, Map, MessageSquare } from "lucide-react";

// SCRUM-141/142: navegación principal y marca, compartidas por la barra lateral y el pie.
export const NAV = [
  { href: "/", label: "Asistente", icon: MessageSquare },
  { href: "/explorar", label: "Explorar grupos", icon: Compass },
  { href: "/universidades", label: "Universidades", icon: Building2 },
  { href: "/comparar", label: "Comparar", icon: GitCompareArrows },
  { href: "/mapa", label: "Mapa", icon: Map },
] as const;

/** Isotipo: un nodo con tres conexiones (grupos enlazados) sobre un cuadrado de tinta. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className={className} fill="none">
      <rect width="24" height="24" rx="6" className="fill-ink" />
      <path d="M12 12 7 7.5M12 12l5.5-3M12 12v5.5" className="stroke-paper" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="12" cy="12" r="2.4" className="fill-paper" />
      <circle cx="7" cy="7.5" r="1.4" className="fill-paper" />
      <circle cx="17.5" cy="9" r="1.4" className="fill-paper" />
      <circle cx="12" cy="17.5" r="1.4" className="fill-prussian" />
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={className}>
      <span className="font-semibold tracking-[-0.02em]">Investiga</span>
      <span className="font-semibold tracking-[-0.02em] text-prussian">ES</span>
    </span>
  );
}
