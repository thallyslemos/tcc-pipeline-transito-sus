import { useEffect, useRef, useState, type ReactNode } from "react";
import InfoTip from "@/components/InfoTip";
import { BRAND_NAME, ViametriaMark } from "@/components/brand/ViametriaLogo";
import type { TermoAjuda } from "@/content/ajuda";
import { medidas, type MedidaId } from "@/content/medidas";
import { metodo } from "@/content/metodo";
import type { Leitura } from "@/lib/leitura";
import { exportarPng } from "@/lib/exportar/rasterizar";
import {
  baixarFiguraAcademica,
  type FormatoFiguraAcademica,
  type ParametrosFiguraAcademica,
} from "@/lib/exportar/academico";

interface Props {
  medidaId: MedidaId;
  children: ReactNode;
  /** Legenda em DOM — nunca a <Legend/> do Recharts (precisa ser o mesmo texto que vai pra figura exportada). */
  legenda?: ReactNode;
  /** Camada 3: saida de gerarLeitura(). null/undefined = nenhuma leitura disponivel pro recorte atual. */
  leitura?: Leitura | null;
  /** "fonte · recorte · extracao · versao". */
  proveniencia?: string;
  /** Alimenta o botao [?] (variante="colchete" do InfoTip); omitido quando nao ha termo de ajuda cadastrado ainda. */
  termoAjuda?: TermoAjuda;
  /**
   * Nome do arquivo PNG (ja resolvido com o recorte da pagina via
   * nomeArquivoExportacao). Presente = mostra o botao "Exportar PNG" que
   * rasteriza a MOLDURA INTEIRA (titulo, nota, grafico, leitura,
   * proveniencia — §11: "uma figura exportada sem moldura nao e citavel").
   * Auditoria M7: antes cada pagina cuidava do proprio ref/botao a mao, so
   * 1 grafico do painel tinha exportacao; agora e um prop da moldura.
   */
  nomeArquivoPng?: string;
  /**
   * Quando informado, habilita exportação acadêmica via Matplotlib no backend
   * (PNG 360 DPI + PDF vetorial), seguindo o padrão editorial do TCC II.
   */
  exportacaoAcademica?: ParametrosFiguraAcademica;
  className?: string;
}

/**
 * design/DESIGN_SYSTEM.md §5.4 — envelope obrigatorio de todo grafico da
 * aplicacao, substitui components/charts/ChartCard.tsx. Camada 1 (titulo de
 * medida) e Camada 2 (nota de metodo) sao fixas, vem de content/medidas.ts
 * e content/metodo.ts; Camada 3 (leitura do recorte) e gerada pelo motor em
 * lib/leitura e SEMPRE se identifica como gerada, citando a regra.
 */
export default function GraficoMoldura({
  medidaId,
  children,
  legenda,
  leitura,
  proveniencia,
  termoAjuda,
  nomeArquivoPng,
  exportacaoAcademica,
  className,
}: Props) {
  const molduraRef = useRef<HTMLDivElement>(null);
  const [exportacao, setExportacao] = useState<"pronta" | "exportando" | "sucesso" | "erro">("pronta");
  const [formatoAtivo, setFormatoAtivo] = useState<FormatoFiguraAcademica>("png");

  useEffect(() => {
    if (exportacao !== "sucesso") return;
    const timeout = setTimeout(() => setExportacao("pronta"), 2000);
    return () => clearTimeout(timeout);
  }, [exportacao]);

  const temExportacao = Boolean(exportacaoAcademica || nomeArquivoPng);

  const aoExportar = async (formato: FormatoFiguraAcademica = "png") => {
    if (!temExportacao || exportacao === "exportando") return;
    setFormatoAtivo(formato);
    setExportacao("exportando");
    try {
      if (exportacaoAcademica) {
        await baixarFiguraAcademica({ ...exportacaoAcademica, formato, dpi: 360 }, nomeArquivoPng);
      } else if (molduraRef.current && nomeArquivoPng) {
        await exportarPng(molduraRef.current, nomeArquivoPng);
      }
      setExportacao("sucesso");
    } catch {
      setExportacao("erro");
    }
  };

  return (
    <div
      ref={molduraRef}
      className={`rounded-md p-4 ${className ?? ""}`}
      style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
    >
      <div className="mb-1 flex items-start justify-between gap-2">
        <h3 className="text-[16px] font-semibold" style={{ color: "var(--ink)" }}>
          {medidas[medidaId]}
        </h3>
        <div className="flex shrink-0 items-center gap-2">
          {temExportacao && (
            <button
              type="button"
              onClick={() => aoExportar("png")}
              disabled={exportacao === "exportando"}
              className="text-[11px] underline disabled:opacity-50 rounded outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)] focus-visible:ring-offset-1"
              style={{ color: "var(--brand)" }}
              title={
                exportacaoAcademica
                  ? "Exportar figura acadêmica em PNG 360 DPI (Matplotlib)"
                  : "Exportar captura PNG"
              }
            >
              {exportacao === "exportando" && formatoAtivo === "png"
                ? "Exportando..."
                : exportacao === "sucesso" && formatoAtivo === "png"
                  ? "Exportado!"
                  : "Exportar PNG"}
            </button>
          )}
          {exportacaoAcademica && (
            <button
              type="button"
              onClick={() => aoExportar("pdf")}
              disabled={exportacao === "exportando"}
              aria-label={`Exportar ${medidaId} em PDF vetorial`}
              className="text-[11px] underline disabled:opacity-50 rounded outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)] focus-visible:ring-offset-1"
              style={{ color: "var(--ink-2)" }}
              title="Exportar figura acadêmica vetorial em PDF (Matplotlib)"
            >
              {exportacao === "exportando" && formatoAtivo === "pdf"
                ? "PDF..."
                : exportacao === "sucesso" && formatoAtivo === "pdf"
                  ? "PDF!"
                  : "PDF"}
            </button>
          )}
          {termoAjuda && <InfoTip termo={termoAjuda} variante="colchete" />}
        </div>
      </div>
      {temExportacao && (
        <p role="status" className={exportacao === "erro" ? "mb-2 text-xs" : "sr-only"}>
          {exportacao === "erro" && "Não foi possível exportar o gráfico. Tente novamente."}
          {exportacao === "exportando" && "Exportando figura PNG..."}
          {exportacao === "sucesso" && "Figura PNG exportada."}
        </p>
      )}
      <p className="mb-3 text-[13px]" style={{ color: "var(--ink-2)" }}>
        {metodo[medidaId]}
      </p>

      {children}

      {legenda && <div className="mt-2">{legenda}</div>}

      {leitura && (
        <div className="mt-3 pt-2" style={{ borderTop: "1px solid var(--border)" }}>
          <p className="text-[13px]" style={{ color: "var(--ink)" }}>
            {leitura.texto}{" "}
            <span className="num text-[11px]" style={{ color: "var(--ink-3)" }}>
              {leitura.gerado ? `gerado · regra ${leitura.regra}` : `suprimido · guarda ${leitura.regra}`}
            </span>
          </p>
        </div>
      )}

      {proveniencia && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <p className="num text-[11px]" style={{ color: "var(--ink-3)" }}>
            {proveniencia}
          </p>
          <span
            className="num inline-flex items-center gap-1.5 text-[11px] font-medium"
            style={{ color: "var(--ink-3)" }}
          >
            <ViametriaMark size={14} decorative />
            {BRAND_NAME}
          </span>
        </div>
      )}
    </div>
  );
}
