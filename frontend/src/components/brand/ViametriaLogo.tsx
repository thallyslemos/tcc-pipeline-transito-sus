/**
 * Identidade visual oficial da Viametria (Design System v2.2 §14).
 *
 * Especificacao aprovada:
 * - Simbolo V1 (Classica): V convergente (--ink) + regua graduada (--brand)
 *   + ponto focal circular (--risk-5, excecao delimitada de marca).
 * - Wordmark T1 (Editorial): "Viametria" em IBM Plex Sans 600, tracking -0,025em.
 * - Descritor D3: "Inteligência em Saúde Viária".
 *
 * Consome exclusivamente CSS custom properties de app/tokens.css (zero hexadecimais).
 */

export const BRAND_NAME = "Viametria";
export const BRAND_DESCRIPTOR = "Inteligência em Saúde Viária";

export interface ViametriaMarkProps {
  /** Largura e altura do simbolo quadrado em pixels (minimo recomendado: 16). */
  size?: number;
  /** Renderiza em tinta unica (--ink) para impressao P&B ou selos neutros. */
  monocromatico?: boolean;
  /** Marca o SVG como puramente decorativo quando acompanhado do wordmark textual. */
  decorative?: boolean;
  className?: string;
}

export function ViametriaMark({
  size = 32,
  monocromatico = false,
  decorative = false,
  className,
}: ViametriaMarkProps) {
  const armFill = "var(--ink)";
  const scaleFill = monocromatico ? "var(--ink)" : "var(--brand)";
  const focalFill = monocromatico ? "var(--ink)" : "var(--risk-5)";

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={`shrink-0 ${className ?? ""}`.trim()}
      aria-hidden={decorative ? true : undefined}
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : BRAND_NAME}
    >
      <polygon
        fill={armFill}
        points="7,9 12.6,9 24,32.56 35.4,9 41,9 26,40 22,40"
      />
      <rect fill={scaleFill} x="18.5" y="9" width="11" height="2.4" rx="0.7" />
      <rect fill={scaleFill} x="20.3" y="14.8" width="7.4" height="2.4" rx="0.7" />
      <circle fill={focalFill} cx="24" cy="22" r="2.4" />
    </svg>
  );
}

export type ViametriaLogoVariante = "sidebar" | "horizontal" | "empilhado" | "compacto";

export interface ViametriaLogoProps {
  variante?: ViametriaLogoVariante;
  monocromatico?: boolean;
  mostrarDescritor?: boolean;
  className?: string;
}

export default function ViametriaLogo({
  variante = "sidebar",
  monocromatico = false,
  mostrarDescritor,
  className,
}: ViametriaLogoProps) {
  const exibirDescritor = mostrarDescritor ?? variante !== "compacto";

  if (variante === "empilhado") {
    return (
      <div
        className={`inline-flex flex-col items-center text-center gap-2 ${className ?? ""}`.trim()}
      >
        <ViametriaMark size={56} monocromatico={monocromatico} decorative />
        <div className="leading-tight">
          <p
            className="text-2xl font-semibold"
            style={{ color: "var(--ink)", letterSpacing: "-0.025em" }}
          >
            {BRAND_NAME}
          </p>
          {exibirDescritor && (
            <p
              className="num mt-1 text-[11px] font-medium uppercase"
              style={{ color: "var(--ink-2)", letterSpacing: "0.08em" }}
            >
              {BRAND_DESCRIPTOR}
            </p>
          )}
        </div>
      </div>
    );
  }

  if (variante === "horizontal") {
    return (
      <div className={`inline-flex items-center gap-3.5 ${className ?? ""}`.trim()}>
        <ViametriaMark size={48} monocromatico={monocromatico} decorative />
        <div className="min-w-0 leading-tight">
          <p
            className="text-2xl font-semibold"
            style={{ color: "var(--ink)", letterSpacing: "-0.025em" }}
          >
            {BRAND_NAME}
          </p>
          {exibirDescritor && (
            <p
              className="num mt-0.5 text-[11px] font-medium uppercase"
              style={{ color: "var(--ink-2)", letterSpacing: "0.08em" }}
            >
              {BRAND_DESCRIPTOR}
            </p>
          )}
        </div>
      </div>
    );
  }

  if (variante === "compacto") {
    return (
      <div className={`inline-flex items-center gap-2 min-w-0 ${className ?? ""}`.trim()}>
        <ViametriaMark size={22} monocromatico={monocromatico} decorative />
        <span
          className="text-sm font-semibold truncate"
          style={{ color: "var(--ink)", letterSpacing: "-0.025em" }}
        >
          {BRAND_NAME}
        </span>
        {exibirDescritor && (
          <>
            <span className="text-xs" style={{ color: "var(--ink-3)" }} aria-hidden="true">
              ·
            </span>
            <span className="text-xs truncate" style={{ color: "var(--ink-2)" }}>
              {BRAND_DESCRIPTOR}
            </span>
          </>
        )}
      </div>
    );
  }

  // variante === "sidebar" (cabeçalho fixo de 248px)
  return (
    <div className={`flex items-center gap-2.5 min-w-0 ${className ?? ""}`.trim()}>
      <ViametriaMark size={32} monocromatico={monocromatico} decorative />
      <div className="min-w-0 leading-tight">
        <p
          className="text-[15px] font-semibold truncate"
          style={{ color: "var(--ink)", letterSpacing: "-0.025em" }}
        >
          {BRAND_NAME}
        </p>
        {exibirDescritor && (
          <p className="text-[11px] truncate" style={{ color: "var(--ink-2)" }}>
            {BRAND_DESCRIPTOR}
          </p>
        )}
      </div>
    </div>
  );
}
