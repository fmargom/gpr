"use client";

import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { MapChartData } from "@/lib/report";

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/**
 * Mapa de las universidades de las alternativas recomendadas (SCRUM-89), con Leaflet y teselas de
 * OpenStreetMap. Cada marcador lleva el número de grupos recomendados de esa universidad; al pulsarlo se
 * listan. Las universidades sin alternativas aparecen atenuadas. Debajo hay una lista equivalente en texto.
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
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(map);
      const bounds: [number, number][] = [];
      for (const u of data.universities) {
        const has = u.groups.length > 0;
        if (has) bounds.push([u.latitude, u.longitude]);
        const icon = L.divIcon({
          className: "",
          iconSize: [34, 34],
          iconAnchor: [17, 17],
          html: `<span style="display:grid;place-items:center;width:34px;height:34px;border-radius:9999px;border:2px solid #fff;box-shadow:0 1px 4px rgba(15,23,42,.4);font:600 13px system-ui;color:#fff;background:${
            has ? "#0f766e" : "#94a3b8"
          }">${has ? u.groups.length : "·"}</span>`,
        });
        const list = has
          ? `<ol style="margin:6px 0 0;padding-left:0;list-style:none">${u.groups
              .map(
                (g) =>
                  `<li style="margin-top:2px">${g.n}. <a href="/grupos/${g.group_id}?volver=%2Finforme">${esc(
                    g.group_name,
                  )}</a> · ${Math.round(100 * g.score)} %</li>`,
              )
              .join("")}</ol>`
          : `<p style="margin:6px 0 0;color:#64748b">Sin alternativas recomendadas</p>`;
        L.marker([u.latitude, u.longitude], { icon, title: `${u.name}: ${u.groups.length} alternativas`, alt: u.name })
          .addTo(map)
          .bindPopup(
            `<strong>${esc(u.name)}</strong><br>${esc(u.city)}${u.preferred ? " · tu ciudad preferida" : ""}${list}`,
          );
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
    <figure className="rounded-xl border border-line bg-white p-4">
      <figcaption className="font-medium text-ink">Dónde están las alternativas</figcaption>
      <div ref={ref} className="z-0 mt-3 h-72 w-full overflow-hidden rounded-lg bg-surface" aria-hidden />
      <ul className="mt-3 grid gap-2 text-sm sm:grid-cols-3">
        {data.universities.map((u) => (
          <li key={u.code} className="rounded-lg border border-line p-2">
            <p className="font-medium text-ink">
              {u.code} · {u.city}
              {u.preferred && (
                <span className="ml-1.5 rounded-full bg-brand-soft px-1.5 py-0.5 text-xs text-brand-strong">
                  tu preferencia
                </span>
              )}
            </p>
            <p className="text-muted">
              {u.groups.length === 0 ? "Sin alternativas" : u.groups.map((g) => `${g.n}. ${g.group_name}`).join(" · ")}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-subtle">
        El marcador sitúa el campus principal de cada universidad (UC3M: Getafe), no la sede de cada grupo.
      </p>
    </figure>
  );
}
