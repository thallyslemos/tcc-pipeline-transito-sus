/**
 * Tokens hexadecimais canonicos da marca Viametria (tema claro) espelhados de
 * `frontend/src/app/tokens.css`.
 *
 * Motivo desta excecao no contrato de hex (`hexContract.test.ts`):
 * O renderizador `ImageResponse` (`next/og` / Satori), usado em
 * `app/opengraph-image.tsx` e `app/twitter-image.tsx`, gera PNG server-side
 * sem cascade CSS e nao resolve `var(--*)`. Centralizar aqui evita hex
 * espalhado e e validado contra `app/tokens.css` em `brandTokens.test.ts`.
 */
export const BRAND_PALETTE_LIGHT = {
  canvas: "#FAFAF9",
  surface: "#FFFFFF",
  sunken: "#F4F4F2",
  border: "#E4E4E0",
  hairline: "#C9C9C3",
  ink: "#22262B",
  ink2: "#5B6169",
  ink3: "#656B73",
  brand: "#2F5C93",
  brandSoft: "#E7EDF5",
  risk: ["#FBEBD9", "#F6D0AE", "#E9A87F", "#CE7551", "#9E3E24"] as const,
} as const;
