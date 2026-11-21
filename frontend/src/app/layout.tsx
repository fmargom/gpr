import type { Metadata, Viewport } from "next";
import { Header } from "@/components/Header";
import { WarmUp } from "@/components/WarmUp";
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
  title: { default: "GPR · Grupos y líneas de investigación", template: "%s · GPR" },
  description:
    "Descubre grupos y líneas de investigación de la UPV, la Universitat de València y la UC3M, con enlace a la fuente oficial.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f2ede3" },
    { media: "(prefers-color-scheme: dark)", color: "#1e1913" },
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
        <footer className="border-t border-line bg-surface">
          <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-6 text-sm text-subtle sm:flex-row sm:justify-between">
            <p>Datos públicos de los portales de investigación de UPV, UV y UC3M.</p>
            <p>Cada ficha enlaza a su fuente oficial.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
