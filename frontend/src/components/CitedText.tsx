import type { Source } from "@/lib/chat";

/**
 * Texto del asistente o del informe: muestra **negrita** y convierte cada cita [n] en un enlace a la ficha
 * oficial del grupo (SCRUM-53). No interpreta HTML. Una cita sin fuente se deja como texto.
 */
export function CitedText({ text, sources = [] }: { text: string; sources?: Source[] }) {
  const byN = new Map(sources.map((s) => [s.n, s]));
  return text.split(/(\*\*[^*]+\*\*|\[\d{1,2}\])/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    const cite = /^\[(\d{1,2})\]$/.exec(part);
    const source = cite ? byN.get(Number(cite[1])) : undefined;
    if (source) {
      return (
        <a
          key={i}
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          title={`Fuente oficial: ${source.group_name} (${source.university_code})`}
          aria-label={`Fuente oficial ${source.n}: ${source.group_name}`}
          className="mx-0.5 inline-block rounded bg-brand-soft px-1 align-baseline text-xs font-semibold text-brand-strong no-underline hover:bg-brand hover:text-white"
        >
          {source.n}
        </a>
      );
    }
    return part;
  });
}
