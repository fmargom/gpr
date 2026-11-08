import type { Metadata, Viewport } from "next";
import { Header } from "@/components/Header";
import { WarmUp } from "@/components/WarmUp";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "GPR · Grupos y líneas de investigación", template: "%s · GPR" },
  description:
    "Descubre grupos y líneas de investigación de la UPV, la Universitat de València y la UC3M, con enlace a la fuente oficial.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body className="flex min-h-dvh flex-col antialiased">
        <a
          href="#contenido"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2"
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
