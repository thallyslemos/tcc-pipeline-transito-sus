import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { BRAND_PALETTE_LIGHT } from "./brandTokens";

const TOKENS_CSS = readFileSync(
  join(__dirname, "..", "..", "app", "tokens.css"),
  "utf-8"
);

function extrairToken(nome: string): string {
  const match = TOKENS_CSS.match(new RegExp(`${nome}:\\s*(#[0-9a-fA-F]{6})\\b`));
  if (!match) {
    throw new Error(`Token ${nome} nao encontrado em app/tokens.css`);
  }
  return match[1].toUpperCase();
}

describe("BRAND_PALETTE_LIGHT (sincronia com app/tokens.css)", () => {
  it("mantem cada cor identica ao respectivo token canonico do tema claro", () => {
    expect(BRAND_PALETTE_LIGHT.canvas).toBe(extrairToken("--canvas"));
    expect(BRAND_PALETTE_LIGHT.surface).toBe(extrairToken("--surface"));
    expect(BRAND_PALETTE_LIGHT.sunken).toBe(extrairToken("--sunken"));
    expect(BRAND_PALETTE_LIGHT.border).toBe(extrairToken("--border"));
    expect(BRAND_PALETTE_LIGHT.hairline).toBe(extrairToken("--hairline"));
    expect(BRAND_PALETTE_LIGHT.ink).toBe(extrairToken("--ink"));
    expect(BRAND_PALETTE_LIGHT.ink2).toBe(extrairToken("--ink-2"));
    expect(BRAND_PALETTE_LIGHT.ink3).toBe(extrairToken("--ink-3"));
    expect(BRAND_PALETTE_LIGHT.brand).toBe(extrairToken("--brand"));
    expect(BRAND_PALETTE_LIGHT.brandSoft).toBe(extrairToken("--brand-soft"));
    expect(BRAND_PALETTE_LIGHT.risk).toEqual([
      extrairToken("--risk-1"),
      extrairToken("--risk-2"),
      extrairToken("--risk-3"),
      extrairToken("--risk-4"),
      extrairToken("--risk-5"),
    ]);
  });
});
