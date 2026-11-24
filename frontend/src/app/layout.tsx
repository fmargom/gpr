import type { Metadata, Viewport } from "next";
import { Header } from "@/components/Header";
import { WarmUp } from "@/components/WarmUp";
import { Footer } from "@/components/Footer";
import { Geist, Geist_Mono } from "next/font/google";
import { THEME_INIT_SCRIPT } from "@/components/ui/theme";
import "./globals.css";

// SCRUM-141: una sola familia (Geist) y su mono para cifras e identificadores.
const geist = Geist({ subsets: ["latin"], variable: "--font-geist", display: "swap" });
const geistMono = Geist_Mono({ subsets: ["latin"], variable: "--font-geist-mono", display: "swap" });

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
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0f0f11" },
  ],
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="es"
      suppressHydrationWarning
      className={`${geist.variable} ${geistMono.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="antialiased">
        <a
          href="#contenido"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-paper focus:px-3 focus:py-2"
        >
          Saltar al contenido
        </a>
        <WarmUp />
        <div className="flex min-h-dvh flex-col lg:flex-row">
          <Header />
          <div className="flex min-w-0 flex-1 flex-col">
            <main id="contenido" className="flex-1">
              {children}
            </main>
            <Footer />
          </div>
        </div>
      </body>
    </html>
  );
}
