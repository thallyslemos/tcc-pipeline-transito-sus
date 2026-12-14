"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  baixarFiguraAcademica,
  type FormatoFiguraAcademica,
  type ParametrosFiguraAcademica,
} from "@/lib/exportar/academico";

interface Props {
  params: ParametrosFiguraAcademica;
  rotulo?: string;
  incluirPdf?: boolean;
  incluirSvg?: boolean;
  disabled?: boolean;
  compacto?: boolean;
}

export default function BotaoExportarAcademico({
  params,
  rotulo = "PNG acadêmico (360 DPI)",
  incluirPdf = true,
  incluirSvg = false,
  disabled = false,
  compacto = false,
}: Props) {
  const [estado, setEstado] = useState<"pronto" | "exportando" | "sucesso" | "erro">("pronto");
  const [formatoAtivo, setFormatoAtivo] = useState<FormatoFiguraAcademica>("png");

  useEffect(() => {
    if (estado !== "sucesso") return;
    const timer = setTimeout(() => setEstado("pronto"), 2200);
    return () => clearTimeout(timer);
  }, [estado]);

  const exportar = async (formato: FormatoFiguraAcademica) => {
    if (disabled || estado === "exportando") return;
    setFormatoAtivo(formato);
    setEstado("exportando");
    try {
      await baixarFiguraAcademica({ ...params, formato, dpi: 360 });
      setEstado("sucesso");
    } catch {
      setEstado("erro");
    }
  };

  const baseClass = compacto
    ? "inline-flex items-center gap-1 text-[11px] underline rounded outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)] focus-visible:ring-offset-1 disabled:opacity-50"
    : "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium bg-[var(--surface)] transition-colors enabled:hover:bg-[var(--sunken)] outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand)] disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <button
        type="button"
        onClick={() => exportar("png")}
        disabled={disabled || estado === "exportando"}
        className={baseClass}
        style={
          compacto
            ? { color: "var(--brand)" }
            : { border: "1px solid var(--border)", color: "var(--ink)" }
        }
        title="Gera imagem acadêmica via Matplotlib (360 DPI, fundo branco, projeção EPSG:5880 para mapas)"
      >
        {!compacto && <Download aria-hidden="true" className="h-3.5 w-3.5" />}
        {estado === "exportando" && formatoAtivo === "png"
          ? "Gerando PNG..."
          : estado === "sucesso" && formatoAtivo === "png"
            ? "PNG exportado!"
            : rotulo}
      </button>

      {incluirPdf && (
        <button
          type="button"
          onClick={() => exportar("pdf")}
          disabled={disabled || estado === "exportando"}
          className={baseClass}
          style={
            compacto
              ? { color: "var(--ink-2)" }
              : { border: "1px solid var(--border)", color: "var(--ink-2)" }
          }
          aria-label={`Exportar ${rotulo} em PDF vetorial`}
          title="Exportar versão vetorial em PDF (Matplotlib, fontes Type 42)"
        >
          {estado === "exportando" && formatoAtivo === "pdf"
            ? "Gerando..."
            : estado === "sucesso" && formatoAtivo === "pdf"
              ? "PDF!"
              : "PDF"}
        </button>
      )}

      {incluirSvg && (
        <button
          type="button"
          onClick={() => exportar("svg")}
          disabled={disabled || estado === "exportando"}
          className={baseClass}
          style={
            compacto
              ? { color: "var(--ink-2)" }
              : { border: "1px solid var(--border)", color: "var(--ink-2)" }
          }
          aria-label={`Exportar ${rotulo} em SVG vetorial`}
          title="Exportar versão vetorial editável em SVG (Matplotlib)"
        >
          {estado === "exportando" && formatoAtivo === "svg"
            ? "Gerando..."
            : estado === "sucesso" && formatoAtivo === "svg"
              ? "SVG!"
              : "SVG"}
        </button>
      )}

      <span role="status" aria-live="polite" className={estado === "erro" ? "text-[11px]" : "sr-only"} style={estado === "erro" ? { color: "var(--risk-5)" } : undefined}>
        {estado === "exportando" && `Gerando figura acadêmica (${formatoAtivo.toUpperCase()})...`}
        {estado === "sucesso" && `Figura acadêmica (${formatoAtivo.toUpperCase()}) exportada.`}
        {estado === "erro" && "Falha ao gerar figura acadêmica."}
      </span>
    </span>
  );
}
