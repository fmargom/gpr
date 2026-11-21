import type { ReactNode } from "react";
import type { Source } from "@/lib/chat";

/**
 * Nota de campo: Markdown mínimo y seguro para `reply` del asistente (SCRUM-116).
 * Admite párrafos, listas (- / 1.), **negrita**, *cursiva*, `código`, citas [n] a la fuente oficial y enlaces
 * [texto](https://…). Nunca interpreta HTML (todo se pinta como texto con React) y solo enlaza http(s).
 * Las tablas Markdown se pintan como tabla sencilla salvo que la interfaz ya las muestre aparte.
 */
export function FieldNote({ text, sources = [] }: { text: string; sources?: Source[] }) {
  const byN = new Map(sources.map((s) => [s.n, s]));
  return <div className="space-y-3 text-base leading-relaxed text-ink">{blocks(text).map((b, i) => renderBlock(b, i, byN))}</div>;
}

type Block =
  | { kind: "p"; lines: string[] }
  | { kind: "ul" | "ol"; items: string[] }
  | { kind: "table"; rows: string[][] }
  | { kind: "h"; text: string };

function blocks(text: string): Block[] {
  const out: Block[] = [];
  for (const raw of text.replace(/\r\n?/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    const last = out[out.length - 1];
    if (!line.trim()) {
      out.push({ kind: "p", lines: [] });
      continue;
    }
    const ul = /^\s*[-*•]\s+(.*)$/.exec(line);
    const ol = /^\s*\d{1,2}[.)]\s+(.*)$/.exec(line);
    if (ul || ol) {
      const kind = ul ? "ul" : "ol";
      const item = (ul ?? ol)![1];
      if (last?.kind === kind) last.items.push(item);
      else out.push({ kind, items: [item] });
      continue;
    }
    if (line.trim().startsWith("|")) {
      const cells = line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      if (cells.every((c) => /^:?-{2,}:?$/.test(c))) continue; // separador |---|
      if (last?.kind === "table") last.rows.push(cells);
      else out.push({ kind: "table", rows: [cells] });
      continue;
    }
    const h = /^#{1,6}\s+(.*)$/.exec(line);
    if (h) {
      out.push({ kind: "h", text: h[1] });
      continue;
    }
    if (last?.kind === "p") last.lines.push(line);
    else out.push({ kind: "p", lines: [line] });
  }
  return out.filter((b) => (b.kind === "p" ? b.lines.length > 0 : true));
}

function renderBlock(b: Block, key: number, byN: Map<number, Source>) {
  switch (b.kind) {
    case "h":
      return (
        <p key={key} className="folio pt-2 text-ink-subtle">
          {inline(b.text, byN)}
        </p>
      );
    case "ul":
    case "ol": {
      const List = b.kind;
      return (
        <List key={key} className="space-y-1.5 border-l border-rule pl-4">
          {b.items.map((it, i) => (
            <li key={i} className="flex max-w-[68ch] gap-3">
              <span aria-hidden className="tabular shrink-0 pt-[0.2em] font-mono text-xs text-ink-subtle">
                {b.kind === "ol" ? String(i + 1).padStart(2, "0") : "—"}
              </span>
              <span className="min-w-0 break-words">{inline(it, byN)}</span>
            </li>
          ))}
        </List>
      );
    }
    case "table": {
      const [head, ...rows] = b.rows;
      return (
        <div key={key} className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink">
                {head.map((c, i) => (
                  <th key={i} scope="col" className="folio py-1.5 pr-4 font-normal text-ink-subtle">
                    {inline(c, byN)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className="border-b border-rule">
                  {r.map((c, j) => (
                    <td key={j} className="tabular py-1.5 pr-4 font-mono text-[0.8125rem]">
                      {inline(c, byN)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }
    default:
      return (
        <p key={key} className="max-w-[68ch] break-words">
          {b.lines.map((l, i) => (
            <span key={i}>
              {i > 0 && <br />}
              {inline(l, byN)}
            </span>
          ))}
        </p>
      );
  }
}

const TOKEN = /(\*\*[^*]+\*\*|\[[^\]\n]+\]\([^)\s]+\)|\[\d{1,2}\]|`[^`\n]+`|\*[^*\s][^*\n]*\*|https?:\/\/[^\s<>()]+)/g;

function safeUrl(url: string): string | null {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}

function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="underline decoration-chlorophyll decoration-1 underline-offset-[3px] transition-colors duration-200 hover:text-chlorophyll"
    >
      {children}
      <span className="sr-only"> (se abre en una pestaña nueva)</span>
      <span aria-hidden> ↗</span>
    </a>
  );
}

function inline(text: string, byN: Map<number, Source>): ReactNode[] {
  return text.split(TOKEN).map((part, i) => {
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold">
          {inline(part.slice(2, -2), byN)}
        </strong>
      );
    }
    const cite = /^\[(\d{1,2})\]$/.exec(part);
    if (cite) {
      const s = byN.get(Number(cite[1]));
      const href = s && safeUrl(s.url);
      if (!s || !href) return part;
      return (
        <a
          key={i}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          title={`Fuente oficial: ${s.group_name} (${s.university_code})`}
          aria-label={`Fuente oficial ${s.n}: ${s.group_name} (se abre en una pestaña nueva)`}
          className="tabular mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-[1px] border border-ink px-1 align-[0.1em] font-mono text-[0.6875rem] leading-none text-ink no-underline transition-colors duration-200 hover:bg-ink hover:text-paper"
        >
          {s.n}
        </a>
      );
    }
    const link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(part);
    if (link) {
      const href = safeUrl(link[2]);
      return href ? (
        <ExternalLink key={i} href={href}>
          {link[1]}
        </ExternalLink>
      ) : (
        link[1]
      );
    }
    if (/^https?:\/\//.test(part)) {
      const href = safeUrl(part);
      return href ? (
        <ExternalLink key={i} href={href}>
          {new URL(href).hostname.replace(/^www\./, "")}
        </ExternalLink>
      ) : (
        part
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={i} className="bg-paper-deep px-1 font-mono text-[0.875em]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={i} className="font-display italic">
          {part.slice(1, -1)}
        </em>
      );
    }
    return part;
  });
}

/**
 * Quita de `reply` lo que la interfaz ya pinta con datos estructurados: la tabla y la conclusión de la
 * comparación, y el bloque de oportunidades (nota + lista de enlaces) que el backend añade al texto.
 */
export function stripStructured(
  reply: string,
  opts: { comparison?: { conclusion: string } | null; opportunitiesNote?: string | null; hasOpportunities?: boolean },
): string {
  let text = reply;
  if (opts.comparison) {
    text = text
      .split("\n")
      .filter((l) => !l.trim().startsWith("|"))
      .join("\n");
    if (opts.comparison.conclusion) text = text.replace(opts.comparison.conclusion, "");
  }
  if (opts.hasOpportunities) {
    if (opts.opportunitiesNote) text = text.replace(opts.opportunitiesNote, "");
    text = text
      .split("\n")
      .filter((l) => !/^\s*-\s+\[[^\]]+\]\(https?:\/\/[^)]+\)/.test(l))
      .join("\n");
  }
  return text.replace(/\n{3,}/g, "\n\n").trim();
}
