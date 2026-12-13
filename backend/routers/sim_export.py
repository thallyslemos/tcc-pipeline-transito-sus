"""API de exportação acadêmica de gráficos, mapas e tabelas em Matplotlib.

Gera figuras prontas para publicação científica (PNG 360 DPI, PDF e SVG vetoriais)
a partir dos mesmos dados servidos pelos endpoints SIM-only, preservando rigor
metodológico, projeção oficial IBGE (SIRGAS 2000 / Brazil Polyconic, EPSG:5880)
e rastreabilidade do recorte no nome do arquivo.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from ..database import get_connection
from ..services import academic_figures as af
from . import sim_only, sim_prelim, sim_temporal

router = APIRouter(prefix="/api/sim/export", tags=["SIM-export"])

Role = Literal["ocorrencia", "residencia"]
ExportFormat = Literal["png", "pdf", "svg"]
FigureType = Literal[
    "painel_sintese",
    "painel_serie_mensal",
    "painel_evolucao_anual",
    "painel_tipo_veiculo",
    "painel_faixa_etaria",
    "painel_sexo",
    "painel_ranking_municipios",
    "municipio_serie",
    "temporal_serie_mensal",
    "temporal_dia_semana",
    "temporal_combinado",
    "temporal_sazonalidade",
    "temporal_outliers",
    "mapa_coropletico",
    "fluxos_mapa",
    "catalogo_metadados",
    "preliminares_comparacao",
]

_MEDIA_TYPES: dict[str, str] = {
    "png": "image/png",
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
}

_SUPPORTED_FIGURES: list[dict[str, str]] = [
    {
        "tipo": "painel_sintese",
        "pagina": "/dashboard",
        "descricao": "Síntese 2x2 do painel SIM (mensal, faixa etária, sexo e top 5 municípios)",
    },
    {
        "tipo": "painel_serie_mensal",
        "pagina": "/dashboard",
        "descricao": "Série mensal de óbitos no recorte",
    },
    {
        "tipo": "painel_evolucao_anual",
        "pagina": "/dashboard",
        "descricao": "Evolução anual dos óbitos",
    },
    {
        "tipo": "painel_tipo_veiculo",
        "pagina": "/dashboard",
        "descricao": "Distribuição de óbitos por tipo de vítima (modal)",
    },
    {
        "tipo": "painel_faixa_etaria",
        "pagina": "/dashboard",
        "descricao": "Distribuição de óbitos por faixa etária",
    },
    {
        "tipo": "painel_sexo",
        "pagina": "/dashboard",
        "descricao": "Distribuição de óbitos por sexo registrado",
    },
    {
        "tipo": "painel_ranking_municipios",
        "pagina": "/ranking",
        "descricao": "Top 10 municípios por absolutos, taxa/100 mil ou taxa/10 mil veículos",
    },
    {
        "tipo": "municipio_serie",
        "pagina": "/municipio",
        "descricao": "Série mensal municipal com população, frota e taxas",
    },
    {
        "tipo": "temporal_serie_mensal",
        "pagina": "/temporal",
        "descricao": "Série temporal mensal (absoluta ou média diária)",
    },
    {
        "tipo": "temporal_dia_semana",
        "pagina": "/temporal",
        "descricao": "Média diária por dia da semana com média geral",
    },
    {
        "tipo": "temporal_combinado",
        "pagina": "/temporal",
        "descricao": "Composição 2 painéis: série mensal + dia da semana",
    },
    {
        "tipo": "temporal_sazonalidade",
        "pagina": "/temporal",
        "descricao": "Sazonalidade nos 12 meses: contagem acumulada vs. média diária ajustada",
    },
    {
        "tipo": "temporal_outliers",
        "pagina": "/temporal",
        "descricao": "Concentração temporal municipal (dia/mês pico + volume anual)",
    },
    {
        "tipo": "mapa_coropletico",
        "pagina": "/mapa",
        "descricao": "Mapa coroplético municipal em projeção EPSG:5880 (classes fixas ou linear)",
    },
    {
        "tipo": "fluxos_mapa",
        "pagina": "/fluxos",
        "descricao": "Mapa de fluxos residência↔ocorrência em EPSG:5880 + barras",
    },
    {
        "tipo": "catalogo_metadados",
        "pagina": "/dados",
        "descricao": "Tabela editorial do catálogo de proveniência e SHA-256",
    },
    {
        "tipo": "preliminares_comparacao",
        "pagina": "/preliminares",
        "descricao": "Comparação mensal SIM preliminar vs. consolidado de referência",
    },
]


def _slug(value: str) -> str:
    norm = unicodedata.normalize("NFD", value)
    ascii_only = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", ascii_only.lower())


def _build_filename(
    tipo: str,
    *,
    uf: str | None,
    regiao: str | None,
    municipio: str | None,
    ano: int | None,
    ano_inicio: int | None,
    ano_fim: int | None,
    dimensao: str,
    formato: str,
    dpi: int,
) -> str:
    scope = _slug(municipio or uf or regiao or "brasil") or "brasil"
    if ano is not None:
        period = str(ano)
    elif ano_inicio is not None or ano_fim is not None:
        period = f"{ano_inicio or 2010}-{ano_fim or 2024}"
    else:
        period = "2010-2024"
    suffix = f"_{dpi}dpi" if formato == "png" else ""
    return f"v01v89_{scope}_{period}_{dimensao}_{_slug(tipo)}{suffix}.{formato}"


@router.get("/tipos")
async def listar_tipos_exportacao() -> dict:
    """Lista todas as figuras acadêmicas disponíveis para exportação em Matplotlib."""
    return {
        "motor": "matplotlib",
        "projecao_mapas": "EPSG:5880 (SIRGAS 2000 / Brazil Polyconic)",
        "formatos": ["png", "pdf", "svg"],
        "dpi_padrao": 360,
        "figuras": _SUPPORTED_FIGURES,
    }


def _resolve_municipio_label(municipio: str | None) -> str | None:
    """Resolve código IBGE (6 ou 7 dígitos) ou nome para 'Município (UF)'."""
    if not municipio:
        return None
    cleaned = municipio.strip()
    if not cleaned:
        return None
    labels = sim_only._municipio_labels(get_connection())
    digits = "".join(c for c in cleaned if c.isdigit())
    if len(digits) >= 6:
        info = labels.get(digits[:6])
        if info and info.get("municipio"):
            uf = info.get("uf", "")
            return f"{info['municipio']} ({uf})" if uf else info["municipio"]
    lowered = cleaned.lower()
    for info in labels.values():
        if str(info.get("municipio", "")).lower() == lowered:
            uf = info.get("uf", "")
            return f"{info['municipio']} ({uf})" if uf else info["municipio"]
    return cleaned


@router.get("/figure")
async def exportar_figura_academica(
    tipo: FigureType = Query(..., description="Identificador da figura acadêmica"),
    formato: ExportFormat = Query("png", description="Formato de saída: png (360 DPI), pdf ou svg"),
    dpi: int = Query(360, ge=150, le=600, description="Resolução em DPI para saída PNG"),
    dimensao: Role = Query("ocorrencia"),
    ano: int | None = Query(None, ge=1900, le=2100),
    ano_inicio: int | None = Query(None, ge=1900, le=2100),
    ano_fim: int | None = Query(None, ge=1900, le=2100),
    uf: str | None = Query(None, min_length=2, max_length=2),
    regiao: str | None = Query(None),
    tipo_veiculo: str | None = Query(None, max_length=80),
    municipio: str | None = Query(None, min_length=1, max_length=80),
    direcao: Literal["origens", "destinos"] = Query("origens"),
    top_n: int = Query(20, ge=1, le=200),
    min_obitos: int = Query(5, ge=1),
    escala: Literal["relative", "total", "vehicle_rate"] = Query("relative"),
    modo_cor: Literal["classes_fixas", "linear"] = Query("classes_fixas"),
    modo_temporal: Literal["obitos", "media_diaria"] = Query("obitos"),
    ordenar_por: Literal["obitos", "taxa_100mil", "taxa_veicular"] = Query("obitos"),
) -> Response:
    """Renderiza e retorna uma figura acadêmica em Matplotlib para o recorte solicitado."""
    municipio_nome = _resolve_municipio_label(municipio)
    filters = {
        "dimensao": dimensao,
        "ano": ano,
        "ano_inicio": ano_inicio,
        "ano_fim": ano_fim,
        "uf": uf.upper() if uf else None,
        "regiao": regiao,
        "tipo_veiculo": tipo_veiculo,
        "municipio": municipio,
        "municipio_nome": municipio_nome,
    }

    payload: bytes

    if tipo in (
        "painel_sintese",
        "painel_serie_mensal",
        "painel_evolucao_anual",
        "painel_tipo_veiculo",
        "painel_faixa_etaria",
        "painel_sexo",
    ):
        summary_data = await sim_only.summary(
            dimensao=dimensao,
            ano=ano,
            uf=uf,
            regiao=regiao,
            tipo_veiculo=tipo_veiculo,
            municipio=municipio,
        )
        if tipo == "painel_sintese":
            mun_data = await sim_only.municipios(
                dimensao=dimensao,
                ano=ano,
                uf=uf,
                regiao=regiao,
                tipo_veiculo=tipo_veiculo,
                search=municipio,
                page=1,
                page_size=20,
            )
            payload = await run_in_threadpool(
                af.render_painel_sintese,
                summary_data,
                mun_data.get("municipios") or [],
                filters,
                fmt=formato,
                dpi=dpi,
            )
        elif tipo == "painel_serie_mensal":
            payload = await run_in_threadpool(
                af.render_painel_serie_mensal, summary_data, filters, fmt=formato, dpi=dpi
            )
        elif tipo == "painel_evolucao_anual":
            payload = await run_in_threadpool(
                af.render_painel_evolucao_anual, summary_data, filters, fmt=formato, dpi=dpi
            )
        elif tipo == "painel_tipo_veiculo":
            payload = await run_in_threadpool(
                af.render_painel_tipo_veiculo, summary_data, filters, fmt=formato, dpi=dpi
            )
        elif tipo == "painel_faixa_etaria":
            payload = await run_in_threadpool(
                af.render_painel_faixa_etaria, summary_data, filters, fmt=formato, dpi=dpi
            )
        else:
            payload = await run_in_threadpool(
                af.render_painel_sexo, summary_data, filters, fmt=formato, dpi=dpi
            )

    elif tipo == "painel_ranking_municipios":
        mun_data = await sim_only.municipios(
            dimensao=dimensao,
            ano=ano,
            uf=uf,
            regiao=regiao,
            tipo_veiculo=tipo_veiculo,
            search=municipio,
            page=1,
            page_size=200,
        )
        payload = await run_in_threadpool(
            af.render_painel_ranking_municipios,
            mun_data,
            filters,
            ordenar_por,
            fmt=formato,
            dpi=dpi,
        )

    elif tipo == "municipio_serie":
        if not municipio:
            raise HTTPException(
                status_code=422,
                detail=(
                    "municipio (código IBGE de 6 ou 7 dígitos) é obrigatório para municipio_serie"
                ),
            )
        detail = await sim_only.municipio(
            cod_mun_ibge=municipio,
            dimensao=dimensao,
            ano=ano,
            tipo_veiculo=tipo_veiculo,
        )
        filters["municipio_nome"] = f"{detail.get('municipio', municipio)} ({detail.get('uf', '')})"
        payload = await run_in_threadpool(
            af.render_municipio_serie, detail, filters, fmt=formato, dpi=dpi
        )

    elif tipo in ("temporal_serie_mensal", "temporal_sazonalidade"):
        cod_mun = municipio if municipio and any(c.isdigit() for c in municipio) else None
        serie = await sim_temporal.serie_mensal(
            dimensao=dimensao,
            ano=ano,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            uf=uf,
            regiao=regiao,
            cod_mun_ibge=cod_mun,
            tipo_veiculo=tipo_veiculo,
        )
        if tipo == "temporal_sazonalidade":
            payload = await run_in_threadpool(
                af.render_temporal_sazonalidade, serie, filters, fmt=formato, dpi=dpi
            )
        else:
            payload = await run_in_threadpool(
                af.render_temporal_serie_mensal,
                serie,
                filters,
                modo_temporal,
                fmt=formato,
                dpi=dpi,
            )

    elif tipo == "temporal_dia_semana":
        cod_mun = municipio if municipio and any(c.isdigit() for c in municipio) else None
        dia = await sim_temporal.dia_semana(
            dimensao=dimensao,
            ano=ano,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            uf=uf,
            regiao=regiao,
            cod_mun_ibge=cod_mun,
            tipo_veiculo=tipo_veiculo,
        )
        payload = await run_in_threadpool(
            af.render_temporal_dia_semana, dia, filters, fmt=formato, dpi=dpi
        )

    elif tipo == "temporal_combinado":
        cod_mun = municipio if municipio and any(c.isdigit() for c in municipio) else None
        serie = await sim_temporal.serie_mensal(
            dimensao=dimensao,
            ano=ano,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            uf=uf,
            regiao=regiao,
            cod_mun_ibge=cod_mun,
            tipo_veiculo=tipo_veiculo,
        )
        dia = await sim_temporal.dia_semana(
            dimensao=dimensao,
            ano=ano,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            uf=uf,
            regiao=regiao,
            cod_mun_ibge=cod_mun,
            tipo_veiculo=tipo_veiculo,
        )
        payload = await run_in_threadpool(
            af.render_temporal_combinado, serie, dia, filters, fmt=formato, dpi=dpi
        )

    elif tipo == "temporal_outliers":
        cod_mun = municipio if municipio and any(c.isdigit() for c in municipio) else None
        out = await sim_temporal.outliers(
            dimensao=dimensao,
            ano=ano,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            uf=uf,
            regiao=regiao,
            tipo_veiculo=tipo_veiculo,
            cod_mun_ibge=cod_mun,
            min_obitos=min_obitos,
            somente_concentrados=True,
        )
        payload = await run_in_threadpool(
            af.render_temporal_outliers, out, filters, fmt=formato, dpi=dpi
        )

    elif tipo == "mapa_coropletico":
        geojson = await sim_only.geo(
            dimensao=dimensao,
            ano=ano,
            uf=uf,
            regiao=regiao,
            tipo_veiculo=tipo_veiculo,
        )
        payload = await run_in_threadpool(
            af.render_mapa_coropletico,
            geojson,
            filters,
            escala,
            modo_cor,
            fmt=formato,
            dpi=dpi,
        )

    elif tipo == "fluxos_mapa":
        if not municipio:
            raise HTTPException(
                status_code=422,
                detail="municipio (código IBGE de 6 ou 7 dígitos) é obrigatório para fluxos_mapa",
            )
        fluxo = await sim_only.fluxos(
            cod_municipio=municipio,
            direcao=direcao,
            ano=ano,
            tipo_veiculo=tipo_veiculo,
            top_n=top_n,
            min_obitos=1,
            incluir_desconhecidos=False,
        )
        geojson = await sim_only.fluxos_geo(
            cod_municipio=municipio,
            direcao=direcao,
            ano=ano,
            tipo_veiculo=tipo_veiculo,
            top_n=top_n,
            min_obitos=1,
        )
        payload = await run_in_threadpool(
            af.render_fluxos_mapa, fluxo, geojson, filters, fmt=formato, dpi=dpi
        )

    elif tipo == "catalogo_metadados":
        catalog = await sim_only.metadata()
        payload = await run_in_threadpool(
            af.render_catalogo_metadados, catalog, fmt=formato, dpi=dpi
        )

    else:  # preliminares_comparacao
        ano_prelim = ano if ano is not None and ano >= 2025 else 2025
        cod_mun = municipio if municipio and any(c.isdigit() for c in municipio) else None
        filters["ano"] = ano_prelim
        prelim_sum = await sim_prelim.summary(
            dimensao=dimensao,
            uf=uf,
            ano=ano_prelim,
            municipio=cod_mun,
        )
        try:
            comp = await sim_prelim.completude(
                dimensao=dimensao,
                uf=uf,
                ano=ano_prelim,
                municipio=cod_mun,
            )
        except HTTPException:
            comp = None
        try:
            cons_sum = await sim_only.summary(
                dimensao=dimensao,
                ano=2024,
                uf=uf,
                regiao=None,
                tipo_veiculo=None,
                municipio=cod_mun,
            )
        except HTTPException:
            cons_sum = None
        payload = await run_in_threadpool(
            af.render_preliminares_comparacao,
            prelim_sum,
            cons_sum,
            comp,
            filters,
            fmt=formato,
            dpi=dpi,
        )

    filename = _build_filename(
        tipo,
        uf=uf,
        regiao=regiao,
        municipio=municipio,
        ano=ano,
        ano_inicio=ano_inicio,
        ano_fim=ano_fim,
        dimensao=dimensao,
        formato=formato,
        dpi=dpi,
    )
    return Response(
        content=payload,
        media_type=_MEDIA_TYPES[formato],
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Figure-Engine": "matplotlib",
            "X-Figure-DPI": str(dpi) if formato == "png" else "vector",
        },
    )
