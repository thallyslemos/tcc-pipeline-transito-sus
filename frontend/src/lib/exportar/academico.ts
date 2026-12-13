import { getApiUrl } from "@/lib/apiUrl";

export type FormatoFiguraAcademica = "png" | "pdf" | "svg";

export type TipoFiguraAcademica =
  | "painel_sintese"
  | "painel_serie_mensal"
  | "painel_evolucao_anual"
  | "painel_tipo_veiculo"
  | "painel_faixa_etaria"
  | "painel_sexo"
  | "painel_ranking_municipios"
  | "municipio_serie"
  | "temporal_serie_mensal"
  | "temporal_dia_semana"
  | "temporal_combinado"
  | "temporal_sazonalidade"
  | "temporal_outliers"
  | "mapa_coropletico"
  | "fluxos_mapa"
  | "catalogo_metadados"
  | "preliminares_comparacao";

export interface ParametrosFiguraAcademica {
  tipo: TipoFiguraAcademica;
  formato?: FormatoFiguraAcademica;
  dpi?: number;
  dimensao?: "ocorrencia" | "residencia";
  ano?: number;
  ano_inicio?: number;
  ano_fim?: number;
  uf?: string;
  regiao?: string;
  tipo_veiculo?: string;
  municipio?: string;
  direcao?: "origens" | "destinos";
  top_n?: number;
  min_obitos?: number;
  escala?: "relative" | "total" | "vehicle_rate";
  modo_cor?: "classes_fixas" | "linear";
  modo_temporal?: "obitos" | "media_diaria";
  ordenar_por?: "obitos" | "taxa_100mil" | "taxa_veicular";
}

export function buildUrlFiguraAcademica(params: ParametrosFiguraAcademica): string {
  const qs = new URLSearchParams();
  qs.set("tipo", params.tipo);
  qs.set("formato", params.formato ?? "png");
  if ((params.formato ?? "png") === "png" && params.dpi) {
    qs.set("dpi", String(params.dpi));
  }
  if (params.dimensao) qs.set("dimensao", params.dimensao);
  if (params.ano != null) qs.set("ano", String(params.ano));
  if (params.ano_inicio != null) qs.set("ano_inicio", String(params.ano_inicio));
  if (params.ano_fim != null) qs.set("ano_fim", String(params.ano_fim));
  if (params.uf) qs.set("uf", params.uf);
  if (params.regiao) qs.set("regiao", params.regiao);
  if (params.tipo_veiculo) qs.set("tipo_veiculo", params.tipo_veiculo);
  if (params.municipio) qs.set("municipio", params.municipio);
  if (params.direcao) qs.set("direcao", params.direcao);
  if (params.top_n != null) qs.set("top_n", String(params.top_n));
  if (params.min_obitos != null) qs.set("min_obitos", String(params.min_obitos));
  if (params.escala) qs.set("escala", params.escala);
  if (params.modo_cor) qs.set("modo_cor", params.modo_cor);
  if (params.modo_temporal) qs.set("modo_temporal", params.modo_temporal);
  if (params.ordenar_por) qs.set("ordenar_por", params.ordenar_por);
  return `${getApiUrl()}/api/sim/export/figure?${qs.toString()}`;
}

function extrairNomeArquivo(contentDisposition: string | null, fallback: string): string {
  if (!contentDisposition) return fallback;
  const match = /filename="?([^";]+)"?/i.exec(contentDisposition);
  return match?.[1] ?? fallback;
}

export async function baixarFiguraAcademica(
  params: ParametrosFiguraAcademica,
  nomeFallback?: string,
): Promise<string> {
  const formato = params.formato ?? "png";
  const url = buildUrlFiguraAcademica({ ...params, formato, dpi: params.dpi ?? 360 });
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Falha ao gerar figura acadêmica (HTTP ${response.status})`);
  }
  const blob = await response.blob();
  const fallback = nomeFallback ?? `sim_${params.tipo}_360dpi.${formato}`;
  const filename = extrairNomeArquivo(response.headers.get("content-disposition"), fallback);

  const objectUrl = URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    link.click();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
  return filename;
}
