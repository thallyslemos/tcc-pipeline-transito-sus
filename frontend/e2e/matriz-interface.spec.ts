import { expect, test } from "@playwright/test";
import {
  aplicarTema,
  capturarEvidencia,
  verificarAxeWcagAA,
  verificarSemOverflowHorizontal,
  VIEWPORTS_MATRIZ,
  type TemaInterface,
} from "./evidencias-interface";

const ROTAS_MATRIZ = [
  { slug: "dashboard", url: "/dashboard?dimensao=ocorrencia&ano=2024&uf=BA", heading: "Painel SIM" },
  { slug: "mapa", url: "/mapa?dimensao=ocorrencia&ano=2024&uf=BA", heading: "Mapa SIM" },
  { slug: "temporal", url: "/temporal?dimensao=ocorrencia&ano=2024&uf=BA", heading: "Analise Temporal" },
  { slug: "ranking", url: "/ranking?dimensao=ocorrencia&ano=2024&uf=BA", heading: "Ranking SIM" },
  { slug: "municipio", url: "/municipio?dimensao=ocorrencia&ano=2024&municipio=293330", heading: "Consulta municipal" },
  { slug: "fluxos", url: "/fluxos?municipio=293330&ano=2024", heading: "Fluxos Residencia-Ocorrencia" },
  { slug: "dados", url: "/dados", heading: "Dados e metadados" },
  { slug: "sobre", url: "/sobre", heading: "Mortalidade por acidentes de transporte no SUS" },
] as const;

const ROTAS_MOBILE_CHECK = ROTAS_MATRIZ.filter((r) =>
  ["dashboard", "ranking", "temporal", "municipio", "dados"].includes(r.slug),
);

test.describe("Matriz de validação de interface (IHM — Ciclo em Estrela e WCAG 2.2 AA)", () => {
  for (const vp of VIEWPORTS_MATRIZ) {
    for (const tema of ["light", "dark"] as TemaInterface[]) {
      test(`layout sem overflow em ${vp.nome} (${tema})`, async ({ page }) => {
        const apiErrors: string[] = [];
        const pageErrors: string[] = [];
        page.on("response", (res) => {
          if (res.url().includes("/api/") && res.status() >= 400) {
            apiErrors.push(`${res.status()} ${res.url()}`);
          }
        });
        page.on("pageerror", (err) => pageErrors.push(err.message));

        await page.setViewportSize({ width: vp.width, height: vp.height });
        await aplicarTema(page, tema);

        const rotas = vp.width <= 360 ? ROTAS_MOBILE_CHECK : ROTAS_MATRIZ.slice(0, 5);
        for (const rota of rotas) {
          await page.goto(rota.url, { waitUntil: "networkidle" });
          await aplicarTema(page, tema);
          await expect(page.getByRole("heading", { name: rota.heading })).toBeVisible();
          await verificarSemOverflowHorizontal(page, `${rota.slug} @ ${vp.nome} (${tema})`);

          if (vp.nome === "desktop-1440" || (vp.nome === "mobile-320" && tema === "light")) {
            await capturarEvidencia(page, `${rota.slug}_${vp.nome}_${tema}`);
          }
        }

        expect(apiErrors, `Erros de API em ${vp.nome}/${tema}`).toEqual([]);
        expect(pageErrors, `Erros JS em ${vp.nome}/${tema}`).toEqual([]);
      });
    }
  }

  for (const tema of ["light", "dark"] as TemaInterface[]) {
    test(`acessibilidade Axe WCAG 2.2 AA e navegação por teclado (${tema})`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await aplicarTema(page, tema);

      for (const rota of ROTAS_MATRIZ) {
        await page.goto(rota.url, { waitUntil: "networkidle" });
        await aplicarTema(page, tema);
        await expect(page.getByRole("heading", { name: rota.heading })).toBeVisible();
        await verificarAxeWcagAA(page, `${rota.slug} (${tema})`);
      }

      // Verifica foco por teclado no painel principal
      await page.goto("/dashboard?dimensao=ocorrencia&ano=2024&uf=BA", { waitUntil: "networkidle" });
      await page.keyboard.press("Tab");
      const focusedTag = await page.evaluate(() => document.activeElement?.tagName ?? "");
      expect(["A", "BUTTON", "INPUT", "SELECT"]).toContain(focusedTag);
    });
  }

  test("exportação acadêmica Matplotlib (PNG 360 DPI) funciona nas telas principais", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. Painel SIM — Síntese 2x2
    await page.goto("/dashboard?dimensao=ocorrencia&ano=2024&uf=BA", { waitUntil: "networkidle" });
    const respDashboard = page.waitForResponse(
      (res) => res.url().includes("/api/sim/export/figure") && res.url().includes("tipo=painel_sintese"),
    );
    await page.getByRole("button", { name: "Síntese 2x2 (PNG 360 DPI)", exact: true }).click();
    const resDash = await respDashboard;
    expect(resDash.status()).toBe(200);
    expect(resDash.headers()["content-type"]).toContain("image/png");
    expect(resDash.headers()["x-figure-engine"]).toBe("matplotlib");
    expect(resDash.headers()["x-figure-dpi"]).toBe("360");

    // 2. Mapa SIM — Mapa coroplético EPSG:5880
    await page.goto("/mapa?dimensao=ocorrencia&ano=2024&uf=BA", { waitUntil: "networkidle" });
    const respMapa = page.waitForResponse(
      (res) => res.url().includes("/api/sim/export/figure") && res.url().includes("tipo=mapa_coropletico"),
    );
    await page.getByRole("button", { name: "Mapa PNG (360 DPI)", exact: true }).click();
    const resMap = await respMapa;
    expect(resMap.status()).toBe(200);
    expect(resMap.headers()["content-type"]).toContain("image/png");
    expect(resMap.headers()["x-figure-engine"]).toBe("matplotlib");

    // 3. Dados e metadados — Catálogo editorial (Figura 2)
    await page.goto("/dados", { waitUntil: "networkidle" });
    const respDados = page.waitForResponse(
      (res) => res.url().includes("/api/sim/export/figure") && res.url().includes("tipo=catalogo_metadados"),
    );
    await page.getByRole("button", { name: "Catálogo PNG (360 DPI)", exact: true }).click();
    const resCat = await respDados;
    expect(resCat.status()).toBe(200);
    expect(resCat.headers()["content-type"]).toContain("image/png");
  });
});
