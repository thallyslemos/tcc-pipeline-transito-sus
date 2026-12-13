import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import ViametriaLogo, {
  BRAND_DESCRIPTOR,
  BRAND_NAME,
  ViametriaMark,
} from "./ViametriaLogo";

describe("ViametriaMark (Design System v2.2 §14)", () => {
  it("renderiza a geometria canonica V1 usando apenas tokens CSS (--ink, --brand, --risk-5)", () => {
    const { container } = render(<ViametriaMark size={32} />);

    const svg = screen.getByRole("img", { name: BRAND_NAME });
    expect(svg).toHaveAttribute("viewBox", "0 0 48 48");
    expect(svg).toHaveAttribute("width", "32");
    expect(svg).toHaveAttribute("height", "32");

    const polygon = container.querySelector("polygon");
    const rects = container.querySelectorAll("rect");
    const circle = container.querySelector("circle");

    expect(polygon).toHaveAttribute("fill", "var(--ink)");
    expect(rects).toHaveLength(2);
    expect(rects[0]).toHaveAttribute("fill", "var(--brand)");
    expect(rects[1]).toHaveAttribute("fill", "var(--brand)");
    expect(circle).toHaveAttribute("fill", "var(--risk-5)");
  });

  it("converge todas as primitivas para --ink no modo monocromatico (impressao P&B)", () => {
    const { container } = render(<ViametriaMark monocromatico />);

    expect(container.querySelector("polygon")).toHaveAttribute("fill", "var(--ink)");
    container.querySelectorAll("rect").forEach((rect) => {
      expect(rect).toHaveAttribute("fill", "var(--ink)");
    });
    expect(container.querySelector("circle")).toHaveAttribute("fill", "var(--ink)");
  });

  it("marca o SVG como aria-hidden quando decorative=true", () => {
    const { container } = render(<ViametriaMark decorative />);
    const svg = container.querySelector("svg");

    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).not.toHaveAttribute("role");
  });
});

describe("ViametriaLogo", () => {
  it("exibe wordmark editorial T1 e descritor D3 na variante padrao sidebar", () => {
    render(<ViametriaLogo />);

    expect(screen.getByText(BRAND_NAME)).toBeInTheDocument();
    expect(screen.getByText(BRAND_DESCRIPTOR)).toBeInTheDocument();
  });

  it("omite o descritor por padrao na variante compacta e permite reativa-lo", () => {
    const { rerender } = render(<ViametriaLogo variante="compacto" />);

    expect(screen.getByText(BRAND_NAME)).toBeInTheDocument();
    expect(screen.queryByText(BRAND_DESCRIPTOR)).not.toBeInTheDocument();

    rerender(<ViametriaLogo variante="compacto" mostrarDescritor />);
    expect(screen.getByText(BRAND_DESCRIPTOR)).toBeInTheDocument();
  });

  it("suporta as variantes horizontal e empilhado", () => {
    const { rerender } = render(<ViametriaLogo variante="horizontal" />);
    expect(screen.getByText(BRAND_NAME)).toBeInTheDocument();
    expect(screen.getByText(BRAND_DESCRIPTOR)).toBeInTheDocument();

    rerender(<ViametriaLogo variante="empilhado" />);
    expect(screen.getByText(BRAND_NAME)).toBeInTheDocument();
    expect(screen.getByText(BRAND_DESCRIPTOR)).toBeInTheDocument();
  });
});
