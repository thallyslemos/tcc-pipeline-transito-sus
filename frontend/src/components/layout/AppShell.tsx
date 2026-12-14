"use client";

import { useState } from "react";
import { Menu } from "lucide-react";
import ViametriaLogo, {
  BRAND_DESCRIPTOR,
  BRAND_NAME,
} from "@/components/brand/ViametriaLogo";
import Sidebar from "./Sidebar";

export default function AppShell({ children }: { children: React.ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen" style={{ backgroundColor: "var(--canvas)" }}>
      <a
        href="#main-content"
        className="absolute -translate-y-full px-4 py-2 text-sm font-medium transition-transform focus-visible:translate-y-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)] z-50 rounded-br-lg"
        style={{
          backgroundColor: "var(--surface)",
          color: "var(--ink)",
          border: "1px solid var(--border)",
          borderTop: "none",
          borderLeft: "none",
        }}
      >
        Pular para o conteúdo principal
      </a>
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="lg:pl-64">
        <header
          className="sticky top-0 z-20 flex h-14 items-center gap-3 px-4 backdrop-blur-md"
          style={{
            backgroundColor: "color-mix(in srgb, var(--surface) 80%, transparent)",
            borderBottom: "1px solid var(--border)",
          }}
        >
          <button
            type="button"
            aria-label="Abrir menu"
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-1.5 transition-colors hover:bg-[var(--sunken)] lg:hidden outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)]"
            style={{ color: "var(--ink-2)" }}
          >
            <Menu className="h-5 w-5" />
          </button>
          <ViametriaLogo variante="compacto" className="lg:hidden" />
          <div className="hidden text-sm font-medium lg:block" style={{ color: "var(--ink-2)" }}>
            {BRAND_NAME} · {BRAND_DESCRIPTOR}
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="scroll-mt-16 p-4 sm:p-6 outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}
