import type { Source } from "@/lib/chat";

/**
 * Texto del informe con estética Herbario (SCRUM-118): **negrita** y citas [n] como llamadas mono que
 * enlazan a la ficha oficial del grupo. No interpreta HTML; una cita sin fuente se deja como texto.
 */
export function ReportText({ text, sources = [] }: { text: string; sources?: Source[] }) {
  const byN = new Map(sources.map((s) => [s.n, s]));
  return text.split(/(\*\*[^*]+\*\*|\[\d{1,2}\])/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-ink">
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
          className="tabular mx-0.5 font-mono text-[0.8em] text-chlorophyll underline decoration-1 underline-offset-2 transition-colors duration-200 hover:text-chlorophyll-ink"
        >
          [{source.n}]
          <span className="sr-only"> Fuente oficial: {source.group_name} (se abre en una pestaña nueva)</span>
        </a>
      );
    }
    return part;
  });
}
