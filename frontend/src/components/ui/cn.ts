/** Une clases condicionales sin dependencias. */
export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

/** Hash FNV-1a de 32 bits: semilla estable a partir de un id. */
export function hashSeed(input: string | number): number {
  const s = String(input);
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** PRNG determinista (mulberry32). Misma semilla ⇒ misma secuencia en servidor y cliente. */
export function prng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Código de catálogo del herbario: UNIVERSIDAD·ÁREA·NNNN (p. ej. `UPV·IA·0042`).
 * El área se abrevia a 2-3 letras (iniciales de palabras significativas).
 */
export function catalogCode(university: string, area: string, id: string | number): string {
  const stop = new Set(["de", "del", "la", "las", "los", "y", "e", "en", "el", "and", "of", "the"]);
  const words = area
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .split(/[^A-Za-z0-9]+/)
    .filter((w) => w && !stop.has(w.toLowerCase()));
  let abbr = words.length >= 2 ? words.slice(0, 3).map((w) => w[0]).join("") : (words[0] ?? "XX").slice(0, 2);
  abbr = abbr.toUpperCase();
  const n = typeof id === "number" ? id : hashSeed(id) % 10000;
  return `${university.toUpperCase()}·${abbr}·${String(n).padStart(4, "0")}`;
}
