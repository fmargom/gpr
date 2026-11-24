import type { MetadataRoute } from "next";

// SCRUM-139: manifiesto de la app con la marca InvestigaES.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "InvestigaES · Grupos y líneas de investigación",
    short_name: "InvestigaES",
    description: "Orientador de investigación universitaria: encuentra el grupo que encaja con tu tema.",
    start_url: "/",
    display: "standalone",
    lang: "es",
    background_color: "#ffffff",
    theme_color: "#0e0e10",
    icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }],
  };
}
