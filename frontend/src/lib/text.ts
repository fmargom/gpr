/** Minúsculas sin acentos: para comparar texto libre sin depender de tildes ni mayúsculas. */
export function normalize(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();
}
