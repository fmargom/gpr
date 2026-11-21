"use client";

import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { MapChartData } from "@/lib/report";

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/**
 * Lámina «Fig. 2» (SCRUM-89, restilizada en SCRUM-118): dónde están los especímenes. Leaflet con teselas de
 * OpenStreetMap en escala de grises y marcadores a tinta (cuadrados, mono). Las universidades sin alternativas
 * se ven en contorno. Debajo, la misma información como lista de localidades (lo que se imprime).
 * El mapa global del proyecto es SCRUM-121.
 */
export function ReportMap({ data }: { data: MapChartData }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current || data.universities.length === 0) return;
    let cancelled = false;
    let map: import("leaflet").Map | undefined;
    void import("leaflet").then((L) => {
      if (cancelled || !ref.current) return;
      map = L.map(ref.current, { scrollWheelZoom: false, attributionControl: true });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 17,
        className: "report-map-tiles",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(map);
      const bounds: [number, number][] = [];
      for (const u of data.universities) {
        const has = u.groups.length > 0;
        if (has) bounds.push([u.latitude, u.longitude]);
        const icon = L.divIcon({
          className: "",
          iconSize: [30, 30],
          iconAnchor: [15, 15],
          html: `<span style="display:grid;place-items:center;width:30px;height:30px;border:1px solid var(--ink);font:500 12px var(--font-mono),monospace;${
            has ? "background:var(--ink);color:var(--paper)" : "background:var(--paper);color:var(--ink-subtle)"
          }">${has ? u.groups.length : "·"}</span>`,
        });
        const list = has
          ? `<ol style="margin:6px 0 0;padding:0;list-style:none">${u.groups
              .map(
                (g) =>
                  `<li style="margin-top:3px"><span style="font-family:var(--font-mono)">${String(g.n).padStart(2, "0")}</span> <a href="/grupos/${g.group_id}?volver=%2Finforme">${esc(
                    g.group_name,
                  )}</a> <span style="font-family:var(--font-mono)">${Math.round(100 * g.score)} %</span></li>`,
              )
              .join("")}</ol>`
          : `<p style="margin:6px 0 0">Sin especímenes recomendados</p>`;
        L.marker([u.latitude, u.longitude], { icon, title: `${u.name}: ${u.groups.length} alternativas`, alt: u.name })
          .addTo(map)
          .bindPopup(`<strong>${esc(u.name)}</strong><br>${esc(u.city)}${u.preferred ? " · tu ciudad preferida" : ""}${list}`);
      }
      const all = data.universities.map((u) => [u.latitude, u.longitude] as [number, number]);
      map.fitBounds(L.latLngBounds(bounds.length > 0 ? bounds : all), { padding: [40, 40], maxZoom: 13 });
    });
    return () => {
      cancelled = true;
      map?.remove();
    };
  }, [data]);

  return (
    <figure className="report-figure border-t border-ink pt-3">
      <figcaption>
        <span className="folio text-ink-subtle">Fig. 2 · Localidades</span>
        <span className="mt-1 block font-display text-xl italic [font-variation-settings:'opsz'_36]">
          Dónde se recolectaron los especímenes
        </span>
      </figcaption>
      <div
        ref={ref}
        className="report-map z-0 mt-4 h-80 w-full overflow-hidden border border-ink bg-paper-deep print:hidden"
        aria-hidden
      />
      <ol className="mt-5 grid gap-x-6 sm:grid-cols-3">
        {data.universities.map((u) => (
          <li key={u.code} className="border-t border-rule py-3">
            <p className="flex flex-wrap items-baseline gap-x-2">
              <span className="tabular font-mono text-sm text-ink">{u.code}</span>
              <span className="text-ink-muted">{u.city}</span>
              {u.preferred && <span className="folio text-chlorophyll">tu preferencia</span>}
            </p>
            <p className="mt-1 text-sm text-ink-muted">
              {u.groups.length === 0 ? (
                <span className="text-ink-subtle">Sin especímenes</span>
              ) : (
                u.groups.map((g) => (
                  <span key={g.group_id} className="block">
                    <span className="tabular font-mono text-xs text-ink-subtle">{String(g.n).padStart(2, "0")}</span>{" "}
                    {g.group_name}
                  </span>
                ))
              )}
            </p>
          </li>
        ))}
      </ol>
      <p className="mt-2 max-w-[68ch] text-sm text-ink-subtle">
        El marcador sitúa el campus principal de cada universidad (UC3M: Getafe), no la sede de cada grupo.
      </p>
    </figure>
  );
}
