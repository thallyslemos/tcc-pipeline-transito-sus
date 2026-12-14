import { ImageResponse } from "next/og";
import { BRAND_DESCRIPTOR, BRAND_NAME } from "@/components/brand/ViametriaLogo";
import { BRAND_PALETTE_LIGHT as P } from "@/lib/theme/brandTokens";

export const alt = `${BRAND_NAME} — ${BRAND_DESCRIPTOR}`;
export const size = {
  width: 1200,
  height: 630,
};
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          backgroundColor: P.canvas,
          color: P.ink,
          padding: "56px 64px",
          fontFamily: "system-ui, -apple-system, sans-serif",
        }}
      >
        {/* Cabecalho: marca Viametria (V1 + T1 + D3) e selo de abrangencia */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            width: "100%",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "20px" }}>
            <svg width="72" height="72" viewBox="0 0 48 48">
              <polygon
                fill={P.ink}
                points="7,9 12.6,9 24,32.56 35.4,9 41,9 26,40 22,40"
              />
              <rect fill={P.brand} x="18.5" y="9" width="11" height="2.4" rx="0.7" />
              <rect fill={P.brand} x="20.3" y="14.8" width="7.4" height="2.4" rx="0.7" />
              <circle fill={P.risk[4]} cx="24" cy="22" r="2.4" />
            </svg>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span
                style={{
                  fontSize: "48px",
                  fontWeight: 700,
                  letterSpacing: "-1.2px",
                  lineHeight: 1.05,
                  color: P.ink,
                }}
              >
                {BRAND_NAME}
              </span>
              <span
                style={{
                  fontSize: "15px",
                  fontWeight: 500,
                  letterSpacing: "1.8px",
                  textTransform: "uppercase",
                  color: P.ink2,
                  marginTop: "6px",
                }}
              >
                {BRAND_DESCRIPTOR}
              </span>
            </div>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              padding: "10px 18px",
              borderRadius: "6px",
              backgroundColor: P.surface,
              border: `1px solid ${P.border}`,
              fontSize: "15px",
              fontWeight: 600,
              letterSpacing: "1.4px",
              color: P.ink2,
            }}
          >
            BRASIL · 5.570 MUNICÍPIOS
          </div>
        </div>

        {/* Bloco editorial central no padrao <Lede> do Design System */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            borderLeft: `4px solid ${P.risk[4]}`,
            paddingLeft: "28px",
            gap: "16px",
            maxWidth: "980px",
          }}
        >
          <span
            style={{
              fontSize: "15px",
              fontWeight: 600,
              letterSpacing: "2px",
              textTransform: "uppercase",
              color: P.brand,
            }}
          >
            VIGILÂNCIA EPIDEMIOLÓGICA · EVIDÊNCIA CITÁVEL
          </span>
          <div
            style={{
              fontSize: "40px",
              fontWeight: 600,
              lineHeight: 1.2,
              letterSpacing: "-0.8px",
              color: P.ink,
            }}
          >
            Análise multidimensional dos efeitos do trânsito na saúde pública.
          </div>
          <div
            style={{
              fontSize: "22px",
              lineHeight: 1.45,
              color: P.ink2,
            }}
          >
            Granularidade municipal, taxas por 100 mil habitantes com denominador auditável e
            recortes reprodutíveis via URL.
          </div>
        </div>

        {/* Rodape de proveniencia + rampa sequencial fixa de 5 classes */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            borderTop: `1px solid ${P.border}`,
            paddingTop: "24px",
            width: "100%",
          }}
        >
          <span
            style={{
              fontSize: "16px",
              fontWeight: 500,
              letterSpacing: "0.4px",
              color: P.ink3,
            }}
          >
            CID-10 V01–V89 · SIM/DATASUS · IBGE 6579 · SENATRAN
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span
              style={{
                fontSize: "13px",
                fontWeight: 600,
                letterSpacing: "1.2px",
                textTransform: "uppercase",
                color: P.ink3,
                marginRight: "6px",
              }}
            >
              TAXA / 100 MIL
            </span>
            {P.risk.map((cor) => (
              <div
                key={cor}
                style={{
                  width: "30px",
                  height: "14px",
                  borderRadius: "2px",
                  backgroundColor: cor,
                  border: `1px solid ${P.border}`,
                }}
              />
            ))}
          </div>
        </div>
      </div>
    ),
    { ...size }
  );
}
