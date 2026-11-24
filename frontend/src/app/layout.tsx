import type { Metadata, Viewport } from "next";
import { Header } from "@/components/Header";
import { WarmUp } from "@/components/WarmUp";
import { Footer } from "@/components/Footer";
import { Fraunces, Hanken_Grotesk, IBM_Plex_Mono } from "next/font/google";
import { THEME_INIT_SCRIPT } from "@/components/ui/theme";
import "./globals.css";

// Herbario (DESIGN.md §4): serif editorial, grotesca sobria y mono de máquina de escribir.
const fraunces = Fraunces({
  subsets: ["latin"],
  variable: "--font-fraunces",
  axes: ["opsz", "SOFT", "WONK"],
  display: "swap",
});
const hanken = Hanken_Grotesk({ subsets: ["latin"], variable: "--font-hanken", display: "swap" });
const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-plex-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "InvestigaES · Grupos y líneas de investigación", template: "%s · InvestigaES" },
  description:
    "InvestigaES: encuentra el grupo de investigación universitario que encaja con tu tema, con enlace a la fuente oficial.",
  applicationName: "InvestigaES",
  openGraph: {
    title: "InvestigaES · Grupos y líneas de investigación",
    description: "Encuentra el grupo de investigación universitario que encaja con tu tema, con su fuente oficial.",
    siteName: "InvestigaES",
    locale: "es_ES",
    type: "website",
  },
  twitter: { card: "summary", title: "InvestigaES", description: "Orientador de investigación universitaria." },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f4f1ea" },
    { media: "(prefers-color-scheme: dark)", color: "#10151d" },
  ],
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="es"
      suppressHydrationWarning
      className={`${fraunces.variable} ${hanken.variable} ${plexMono.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="flex min-h-dvh flex-col antialiased">
        <a
          href="#contenido"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-paper focus:px-3 focus:py-2"
        >
          Saltar al contenido
        </a>
        <WarmUp />
        <Header />
        <main id="contenido" className="flex-1">
          {children}
        </main>
        <Footer />
      </body>
    </html>
  );
}
