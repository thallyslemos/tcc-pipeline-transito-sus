import type { Metadata } from "next";
import Script from "next/script";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";
import ThemeProvider from "@/components/ThemeProvider";
import AppShell from "@/components/layout/AppShell";
import "./globals.css";

// Design system v2.1 (design/DESIGN_SYSTEM.md §2): duas familias, IBM Plex
// Sans (texto) e IBM Plex Mono (todo numero, tabular). display:"swap" evita
// bloquear a primeira renderizacao.
const plexSans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
  variable: "--font-sans",
});
const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  display: "swap",
  variable: "--font-mono",
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000"),
  title: "Viametria · Inteligência em Saúde Viária",
  description:
    "Plataforma nacional de análise multidimensional dos efeitos do trânsito na saúde pública com granularidade municipal (SIM/DATASUS · IBGE · SENATRAN).",
  openGraph: {
    title: "Viametria · Inteligência em Saúde Viária",
    description:
      "Análise multidimensional dos efeitos do trânsito na saúde pública com granularidade municipal, taxas com denominador auditável e recortes citáveis.",
    siteName: "Viametria",
    locale: "pt_BR",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "Viametria · Inteligência em Saúde Viária",
    description:
      "Análise multidimensional dos efeitos do trânsito na saúde pública com granularidade municipal e denominadores auditáveis.",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" suppressHydrationWarning>
      <body className={`${plexSans.variable} ${plexMono.variable} antialiased`}>
        <Script src="/runtime-config" strategy="beforeInteractive" />
        <ThemeProvider>
          <AppShell>{children}</AppShell>
        </ThemeProvider>
      </body>
    </html>
  );
}
