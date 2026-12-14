import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export type TemaInterface = "light" | "dark";

export const VIEWPORTS_MATRIZ = [
  { nome: "desktop-1440", width: 1440, height: 900 },
  { nome: "tablet-768", width: 768, height: 1024 },
  { nome: "mobile-320", width: 320, height: 667 },
] as const;

const DIR_EVIDENCIAS = path.resolve(process.cwd(), "test-results", "evidencias");

export async function aplicarTema(page: Page, tema: TemaInterface): Promise<void> {
  await page.addInitScript((t: TemaInterface) => {
    try {
      window.localStorage.setItem("theme", t);
    } catch {
      // ignora se localStorage não estiver acessível
    }
  }, tema);

  await page.evaluate((t: TemaInterface) => {
    try {
      window.localStorage.setItem("theme", t);
    } catch {
      // ignora
    }
    document.documentElement.classList.toggle("dark", t === "dark");
  }, tema);
}

export async function aguardarEstabilidadeVisual(page: Page): Promise<void> {
  await page.addStyleTag({
    content: `
      *, *::before, *::after {
        animation-duration: 0s !important;
        animation-delay: 0s !important;
        transition-duration: 0s !important;
        transition-delay: 0s !important;
        caret-color: transparent !important;
      }
    `,
  });

  await page.evaluate(async () => {
    if ("fonts" in document) {
      await document.fonts.ready;
    }
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)),
    );
  });
}

export async function capturarEvidencia(page: Page, nome: string): Promise<string | null> {
  if (process.env.TCC_EVIDENCIAS_INTERFACE !== "1") return null;
  fs.mkdirSync(DIR_EVIDENCIAS, { recursive: true });
  await aguardarEstabilidadeVisual(page);
  const destino = path.join(DIR_EVIDENCIAS, `${nome}.png`);
  await page.screenshot({ path: destino, fullPage: true });
  return destino;
}

export async function verificarSemOverflowHorizontal(
  page: Page,
  contexto: string,
  toleranciaPx = 2,
): Promise<void> {
  const medidas = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  expect(
    medidas.scrollWidth,
    `Overflow horizontal em ${contexto}: scrollWidth=${medidas.scrollWidth} > innerWidth=${medidas.innerWidth}`,
  ).toBeLessThanOrEqual(medidas.innerWidth + toleranciaPx);
}

export async function verificarAxeWcagAA(page: Page, contexto: string): Promise<void> {
  const resultado = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .exclude(".maplibregl-canvas")
    .analyze();

  const graves = resultado.violations.filter(
    (v) => v.impact === "critical" || v.impact === "serious",
  );
  const resumo = graves.map((v) => {
    const amostras = v.nodes
      .slice(0, 3)
      .map((n) => `${n.target.join(" ")} -> ${n.failureSummary?.split("\n").slice(0, 2).join(" ")}`)
      .join(" | ");
    return `[${v.impact}] ${v.id}: ${v.help} (${v.nodes.length} nós: ${amostras})`;
  });
  expect(resumo, `Violações Axe WCAG 2.2 AA em ${contexto}`).toEqual([]);
}
