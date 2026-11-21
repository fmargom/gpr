import type { NetworkNode } from "@/types/domain";

export type Placed = { node: NetworkNode; x: number; y: number };
export type AreaArc = { area: string; count: number; x: number; y: number; angle: number };

const SPACING = 4.2;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));

/**
 * Coloca los grupos de una universidad alrededor de su sello: cada área ocupa un sector angular
 * proporcional a sus grupos y, dentro, los grupos siguen una espiral filotáctica (como semillas).
 */
export function layoutGroups(
  nodes: NetworkNode[],
  cx: number,
  cy: number,
): {
  placed: Placed[];
  areas: AreaArc[];
  radius: number;
} {
  const byArea = new Map<string, NetworkNode[]>();
  for (const n of nodes) {
    const a = n.area ?? "Sin área";
    byArea.set(a, [...(byArea.get(a) ?? []), n]);
  }
  const groups = [...byArea.entries()].sort((a, b) => b[1].length - a[1].length);
  const total = nodes.length || 1;
  const placed: Placed[] = [];
  const areas: AreaArc[] = [];
  let start = -Math.PI / 2;
  let radius = 10;
  const inner = 7;
  for (const [area, list] of groups) {
    const span = (2 * Math.PI * list.length) / total;
    list.forEach((node, i) => {
      // Posición i dentro del sector: radio por √i (área constante), ángulo con paso áureo plegado al sector.
      const r = inner + SPACING * Math.sqrt((i * (2 * Math.PI)) / Math.max(span, 0.35) + 1) * 0.9;
      const frac =
        groups.length === 1 ? ((i * GOLDEN) / (2 * Math.PI)) % 1 : 0.12 + 0.76 * (((i * GOLDEN) / (2 * Math.PI)) % 1);
      const ang = start + span * frac;
      placed.push({ node, x: cx + Math.cos(ang) * r, y: cy + Math.sin(ang) * r });
      radius = Math.max(radius, r);
    });
    const mid = start + span / 2;
    areas.push({ area, count: list.length, x: mid, y: 0, angle: mid });
    start += span;
  }
  const labelR = radius + 6;
  for (const a of areas) {
    a.x = cx + Math.cos(a.angle) * labelR;
    a.y = cy + Math.sin(a.angle) * labelR;
  }
  return { placed, areas, radius: labelR };
}
