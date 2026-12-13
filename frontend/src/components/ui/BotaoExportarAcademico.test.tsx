import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { baixarFiguraAcademica } from "@/lib/exportar/academico";
import BotaoExportarAcademico from "./BotaoExportarAcademico";

vi.mock("@/lib/exportar/academico", () => ({
  baixarFiguraAcademica: vi.fn(),
}));

describe("BotaoExportarAcademico", () => {
  it("exporta PNG 360 DPI e exibe feedback acessivel", async () => {
    vi.mocked(baixarFiguraAcademica).mockResolvedValueOnce("v01v89_ba_2024.png");
    render(
      <BotaoExportarAcademico
        params={{ tipo: "mapa_coropletico", uf: "BA", ano: 2024 }}
        rotulo="Mapa PNG (360 DPI)"
        incluirPdf
        incluirSvg
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Mapa PNG (360 DPI)" }));

    await waitFor(() => {
      expect(baixarFiguraAcademica).toHaveBeenCalledWith({
        tipo: "mapa_coropletico",
        uf: "BA",
        ano: 2024,
        formato: "png",
        dpi: 360,
      });
    });
    expect(screen.getByRole("status")).toHaveTextContent(/exportada/i);
  });

  it("exporta PDF vetorial quando clicado", async () => {
    vi.mocked(baixarFiguraAcademica).mockResolvedValueOnce("v01v89_ba_2024.pdf");
    render(
      <BotaoExportarAcademico
        params={{ tipo: "catalogo_metadados" }}
        rotulo="Catálogo PNG"
        incluirPdf
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /PDF vetorial/i }));

    await waitFor(() => {
      expect(baixarFiguraAcademica).toHaveBeenCalledWith({
        tipo: "catalogo_metadados",
        formato: "pdf",
        dpi: 360,
      });
    });
  });

  it("sinaliza erro quando a API falha", async () => {
    vi.mocked(baixarFiguraAcademica).mockRejectedValueOnce(new Error("HTTP 500"));
    render(<BotaoExportarAcademico params={{ tipo: "painel_sintese" }} />);

    fireEvent.click(screen.getByRole("button", { name: "PNG acadêmico (360 DPI)" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Falha ao gerar figura/i);
    });
  });
});
