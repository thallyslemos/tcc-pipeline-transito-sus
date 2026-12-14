import { describe, expect, it, vi } from "vitest";
import { buildUrlFiguraAcademica } from "./academico";

vi.mock("@/lib/apiUrl", () => ({ getApiUrl: () => "http://localhost:8000" }));

describe("buildUrlFiguraAcademica", () => {
  it("monta URL com recorte, escala e 360 DPI para mapas", () => {
    const url = buildUrlFiguraAcademica({
      tipo: "mapa_coropletico",
      formato: "png",
      dpi: 360,
      dimensao: "ocorrencia",
      uf: "BA",
      ano: 2024,
      escala: "relative",
      modo_cor: "linear",
    });

    expect(url).toContain("http://localhost:8000/api/sim/export/figure?");
    expect(url).toContain("tipo=mapa_coropletico");
    expect(url).toContain("formato=png");
    expect(url).toContain("dpi=360");
    expect(url).toContain("uf=BA");
    expect(url).toContain("ano=2024");
    expect(url).toContain("modo_cor=linear");
  });

  it("omite dpi para saidas vetoriais PDF/SVG", () => {
    const url = buildUrlFiguraAcademica({
      tipo: "fluxos_mapa",
      formato: "pdf",
      dpi: 360,
      municipio: "291125",
      direcao: "origens",
      ano: 2024,
    });

    expect(url).toContain("formato=pdf");
    expect(url).toContain("municipio=291125");
    expect(url).not.toContain("dpi=");
  });
});
