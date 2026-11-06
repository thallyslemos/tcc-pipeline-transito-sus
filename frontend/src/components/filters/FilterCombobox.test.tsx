import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import FilterCombobox from "./FilterCombobox";

describe("FilterCombobox", () => {
  it("referencia apenas opções visíveis e seleciona pelo teclado", () => {
    const onChange = vi.fn();
    render(
      <FilterCombobox id="uf" label="UF" options={[{ value: "BA", label: "Bahia" }]}
        value="" onChange={onChange} />
    );
    const input = screen.getByRole("combobox", { name: "UF" });
    fireEvent.focus(input);
    expect(input).not.toHaveAttribute("aria-activedescendant");
    fireEvent.keyDown(input, { key: "ArrowUp" });
    expect(input).toHaveAttribute("aria-activedescendant", screen.getByRole("option", { name: "Bahia" }).id);
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("BA");
    expect(input).toHaveAttribute("aria-expanded", "false");
    expect(input).not.toHaveAttribute("aria-activedescendant");
  });

  it("anuncia busca sem resultados e permite selecionar o recorte padrão", () => {
    const onChange = vi.fn();
    render(
      <FilterCombobox id="uf" label="UF" options={[{ value: "BA", label: "Bahia" }]}
        value="BA" onChange={onChange} />
    );
    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "XYZ" } });
    expect(screen.getByRole("status")).toHaveTextContent("Nenhum resultado");
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("");
  });
});
