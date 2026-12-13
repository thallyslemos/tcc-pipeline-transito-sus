"""Motor de figuras acadêmicas em Matplotlib (PNG 360 DPI, PDF e SVG vetoriais).

Segue o padrão editorial estabelecido para o artigo do TCC II:
- Paleta sóbria em alto contraste (azul #2878D8, laranja #F06A32, grafite #262626)
- Fundo branco, sem elementos de navegação da interface web
- Tipografia DejaVu Sans, formatação numérica pt-BR (ponto de milhar, vírgula decimal)
- Mapas em projeção SIRGAS 2000 / Brazil Polyconic (EPSG:5880), seta de Norte
  geográfico, barra de escala métrica e hachura para municípios sem registro
- Renderização thread-safe usando ``Figure`` + ``FigureCanvasAgg`` (sem estado global
  do ``pyplot``).
"""

from __future__ import annotations

import calendar
import io
import math
import textwrap
from collections import defaultdict
from datetime import datetime
from typing import Any, Literal

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.backends.backend_svg import FigureCanvasSVG
from matplotlib.cm import ScalarMappable
from matplotlib.collections import PatchCollection
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .polyconic import (
    ProjectedFeature,
    choose_scale_bar_km,
    north_unit_vector,
    project_feature_collection,
)

# Garante backend headless mesmo em ambientes sem display.
matplotlib.use("Agg")

BLUE = "#2878D8"
ORANGE = "#F06A32"
INK = "#262626"
MUTED = "#555555"
GRAY = "#777777"
GRID = "#E4E4E4"
MISSING_BG = "#F2F2F2"
MISSING_EDGE = "#BBBBBB"
MAP_PALETTE = ["#E6EFF9", "#B9D4EF", "#7AA9DF", "#3E7DBD", "#154E88"]
MONTHS_PT = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
WEEKDAYS_PT = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

ExportFormat = Literal["png", "pdf", "svg"]

_ACADEMIC_RC: dict[str, Any] = {
    "font.family": "DejaVu Sans",
    "font.size": 11.5,
    "axes.labelsize": 11.5,
    "axes.titlesize": 12.5,
    "axes.titleweight": "normal",
    "axes.edgecolor": "#8C8C88",
    "axes.labelcolor": "#444444",
    "xtick.color": "#555555",
    "ytick.color": "#555555",
    "text.color": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.8,
    "grid.color": GRID,
    "grid.linewidth": 0.7,
    "legend.frameon": False,
    "savefig.facecolor": "white",
    "figure.facecolor": "white",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "hatch.linewidth": 0.45,
}

_DATASET_LABELS: dict[str, str] = {
    "sim_silver_nacional_v2": "SIM Silver nacional",
    "sim_gold_municipio_mes_ocorrencia_v1": "Gold por ocorrência",
    "sim_gold_municipio_mes_residencia_v1": "Gold por residência",
    "sim_gold_fluxos_residencia_ocorrencia_v1": "Gold de fluxos",
    "ibge_dim_municipio": "IBGE municípios",
    "ibge_populacao": "IBGE população",
    "ibge_malhas_municipios": "IBGE malhas",
    "senatran_frota": "SENATRAN origem",
    "senatran_frota_gold_municipio_ano": "Frota município\u2013ano",
    "senatran_frota_gold_municipio_ano_tipo": "Frota por tipo",
}


def fmt_br(value: float | int, decimals: int = 0) -> str:
    """Formata número no padrão brasileiro (1.234,5)."""
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _br_formatter(decimals: int = 0) -> FuncFormatter:
    return FuncFormatter(lambda v, _pos: fmt_br(v, decimals))


def _style_axis(ax: Any, axis: str = "y", decimals: int = 0, integer: bool = True) -> None:
    ax.set_axisbelow(True)
    ax.grid(axis=axis)
    ax.tick_params(length=3)
    if axis == "y":
        ax.yaxis.set_major_formatter(_br_formatter(decimals))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=integer))
    else:
        ax.xaxis.set_major_formatter(_br_formatter(decimals))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=integer))


def _new_figure(figsize: tuple[float, float]) -> Figure:
    return Figure(figsize=figsize, facecolor="white")


def _draw_header(fig: Figure, main: str, subtitle: str) -> None:
    h = fig.get_figheight()
    fig.suptitle(main, x=0.06, y=1.0 - 0.12 / h, ha="left", va="top", fontsize=15, color=INK)
    fig.text(0.06, 1.0 - 0.48 / h, subtitle, fontsize=10.8, color=MUTED, ha="left", va="top")


def _draw_source(fig: Figure, text: str, y: float = 0.015) -> None:
    fig.text(0.06, y, text, fontsize=8.8, color=MUTED, ha="left", va="bottom", linespacing=1.42)


def _describe_scope(filters: dict[str, Any]) -> str:
    parts: list[str] = []
    if filters.get("municipio_nome"):
        parts.append(str(filters["municipio_nome"]))
    elif filters.get("uf"):
        parts.append(f"UF {filters['uf']}")
    elif filters.get("regiao"):
        parts.append(f"Região {filters['regiao']}")
    else:
        parts.append("Brasil")

    ano = filters.get("ano")
    ano_inicio = filters.get("ano_inicio")
    ano_fim = filters.get("ano_fim")
    if ano is not None:
        parts.append(str(ano))
    elif ano_inicio is not None or ano_fim is not None:
        parts.append(f"{ano_inicio or 2010}\u2013{ano_fim or 2024}")
    else:
        parts.append("2010\u20132024")

    dim = "residência" if filters.get("dimensao") == "residencia" else "ocorrência"
    parts.append(f"município de {dim}")

    if filters.get("tipo_veiculo"):
        parts.append(f"categoria: {filters['tipo_veiculo']}")
    return " | ".join(parts)


def _draw_empty(fig: Figure, main: str, subtitle: str, reason: str, footer: str) -> Figure:
    ax = fig.add_subplot(111)
    ax.axis("off")
    _draw_header(fig, main, subtitle)
    ax.text(
        0.5,
        0.5,
        reason,
        ha="center",
        va="center",
        fontsize=11.5,
        color=MUTED,
        transform=ax.transAxes,
    )
    _draw_source(fig, footer)
    return fig


def serialize_figure(fig: Figure, fmt: ExportFormat = "png", dpi: int = 360) -> bytes:
    """Serializa uma ``Figure`` em PNG (360 DPI padrão), PDF ou SVG."""
    buf = io.BytesIO()
    with matplotlib.rc_context(_ACADEMIC_RC):
        if fmt == "pdf":
            FigureCanvasPdf(fig)
            fig.savefig(buf, format="pdf", bbox_inches="tight", pad_inches=0.14)
        elif fmt == "svg":
            FigureCanvasSVG(fig)
            fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.14)
        else:
            FigureCanvasAgg(fig)
            fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", pad_inches=0.14)
    return buf.getvalue()


def _render_with_rc(fn, *args, fmt: ExportFormat = "png", dpi: int = 360, **kwargs) -> bytes:
    with matplotlib.rc_context(_ACADEMIC_RC):
        fig = fn(*args, **kwargs)
        return serialize_figure(fig, fmt=fmt, dpi=dpi)


# ---------------------------------------------------------------------------
# 1. Painel SIM — Síntese 2x2 e gráficos individuais
# ---------------------------------------------------------------------------


def _build_painel_sintese(
    summary: dict[str, Any], top_municipios: list[dict[str, Any]], filters: dict[str, Any]
) -> Figure:
    fig = _new_figure((9.4, 7.5))
    total = int(summary.get("total_obitos") or 0)
    n_mun = int(summary.get("municipios") or 0)
    scope = _describe_scope(filters)
    mun_nome = filters.get("municipio_nome")
    title_main = "Síntese da mortalidade por acidentes de transporte terrestre"
    if filters.get("tipo_veiculo") and mun_nome:
        title_main = f"Mortalidade ({filters['tipo_veiculo']}) — {mun_nome}"
    elif filters.get("tipo_veiculo"):
        title_main = f"Mortalidade ({filters['tipo_veiculo']}) por acidentes de trânsito"
    elif mun_nome:
        title_main = f"Síntese da mortalidade no trânsito — {mun_nome}"
    mun_plural = "município" if n_mun == 1 else "municípios"
    subtitle = f"{scope} | {fmt_br(total)} óbitos | {fmt_br(n_mun)} {mun_plural} com registro"
    footer = (
        "Fonte: SIM/DATASUS (CID-10 V01\u2013V89), mesma API do sistema.\n"
        "Contagens por município e data do óbito; não representam o local ou a data do sinistro."
    )
    if total == 0:
        return _draw_empty(
            fig, title_main, subtitle, "Sem registros no recorte selecionado.", footer
        )

    axs = fig.subplots(2, 2)
    fig.subplots_adjust(left=0.13, right=0.96, bottom=0.14, top=0.84, wspace=0.52, hspace=0.68)
    _draw_header(fig, title_main, subtitle)

    # (a) Distribuição mensal
    ax = axs[0, 0]
    meses = summary.get("obitos_por_mes") or []
    if meses:
        vals = [int(p.get("total", 0)) for p in meses]
        xs = np.arange(len(vals))
        ax.plot(xs, vals, "o-" if len(vals) <= 24 else "-", color=BLUE, lw=1.8, ms=3.5)
        peak_i = int(np.argmax(vals))
        ax.scatter([peak_i], [vals[peak_i]], color=ORANGE, s=52, zorder=4)
        ax.annotate(
            fmt_br(vals[peak_i]),
            (peak_i, vals[peak_i]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            color=ORANGE,
            fontsize=9.5,
        )
        if len(meses) == 12:
            tick_idx = [0, 2, 4, 6, 8, 11]
            ax.set_xticks(tick_idx, [MONTHS_PT[i] for i in tick_idx])
        else:
            step = max(1, len(meses) // 5)
            tick_idx = list(range(0, len(meses), step))
            if tick_idx[-1] != len(meses) - 1:
                tick_idx.append(len(meses) - 1)
            ax.set_xticks(tick_idx, [str(meses[i].get("competencia", ""))[:7] for i in tick_idx])
            ax.tick_params(axis="x", labelsize=8.5, rotation=20)
        ax.set_ylim(0, max(vals) * 1.24 if max(vals) > 0 else 1)
    ax.set_ylabel("Óbitos")
    ax.set_title("(a) Distribuição mensal", loc="left", pad=12)
    _style_axis(ax, "y")

    # (b) Faixa etária
    ax = axs[0, 1]
    faixas = summary.get("obitos_por_faixa_etaria") or []
    if faixas:
        vals = [int(r.get("total", 0)) for r in faixas]
        labels = [str(r.get("faixa_etaria", "")) for r in faixas]
        y = np.arange(len(vals))
        ax.barh(y, vals, color=BLUE, height=0.64)
        ax.set_yticks(y, labels)
        ax.invert_yaxis()
        mx = max(vals) if vals else 1
        ax.set_xlim(0, mx * 1.24)
        for i, v in enumerate(vals):
            ax.text(v + mx * 0.02, i, fmt_br(v), va="center", fontsize=9.2)
    ax.set_xlabel("Óbitos")
    ax.set_title("(b) Faixa etária (anos)", loc="left", pad=12)
    _style_axis(ax, "x")

    # (c) Sexo registrado
    ax = axs[1, 0]
    sexos = summary.get("obitos_por_sexo") or []
    if sexos:
        vals = [int(r.get("total", 0)) for r in sexos]
        labels = [str(r.get("sexo", "")) for r in sexos]
        colors = [BLUE, ORANGE, GRAY][: len(vals)]
        x = np.arange(len(vals))
        ax.bar(x, vals, color=colors, width=0.54)
        ax.set_xticks(x, labels)
        mx = max(vals) if vals else 1
        ax.set_ylim(0, mx * 1.32)
        for i, v in enumerate(vals):
            pct = (100.0 * v / total) if total > 0 else 0.0
            ax.text(
                i,
                v + mx * 0.03,
                f"{fmt_br(v)}\n({fmt_br(pct, 1)}%)",
                ha="center",
                va="bottom",
                fontsize=9.5,
            )
    ax.set_ylabel("Óbitos")
    ax.set_title("(c) Sexo registrado", loc="left", pad=12)
    _style_axis(ax, "y")

    # (d) Cinco maiores contagens (ou Tipo de vítima quando filtrado para 1 município)
    ax = axs[1, 1]
    single_mun = bool(mun_nome) or n_mun <= 1
    if single_mun:
        veics = list(summary.get("obitos_por_tipo_veiculo") or [])[:6]
        if veics:
            vals = [int(r.get("total", 0)) for r in veics]
            labels = [textwrap.fill(str(r.get("tipo_veiculo", "N/D")), 18) for r in veics]
            y = np.arange(len(vals))
            ax.barh(y, vals, color=BLUE, height=0.6)
            ax.set_yticks(y, labels)
            ax.invert_yaxis()
            mx = max(vals) if vals else 1
            ax.set_xlim(0, mx * 1.28)
            for i, v in enumerate(vals):
                ax.text(v + mx * 0.02, i, fmt_br(v), va="center", fontsize=9.5)
        ax.set_xlabel("Óbitos")
        ax.set_title("(d) Tipo de vítima (modal)", loc="left", pad=12)
        _style_axis(ax, "x")
    else:
        top5 = sorted(top_municipios, key=lambda r: int(r.get("obitos", 0)), reverse=True)[:5]
        if top5:
            vals = [int(r.get("obitos", 0)) for r in top5]
            labels = [
                textwrap.fill(f"{r.get('municipio', '')} ({r.get('uf', '')})", 18) for r in top5
            ]
            y = np.arange(len(vals))
            ax.barh(y, vals, color=BLUE, height=0.6)
            ax.set_yticks(y, labels)
            ax.invert_yaxis()
            mx = max(vals) if vals else 1
            ax.set_xlim(0, mx * 1.26)
            for i, v in enumerate(vals):
                ax.text(v + mx * 0.02, i, fmt_br(v), va="center", fontsize=9.5)
        ax.set_xlabel("Óbitos")
        ax.set_title("(d) Cinco maiores contagens", loc="left", pad=12)
        _style_axis(ax, "x")

    _draw_source(fig, footer)
    return fig


def _build_painel_serie_mensal(summary: dict[str, Any], filters: dict[str, Any]) -> Figure:
    fig = _new_figure((8.8, 4.9))
    meses = summary.get("obitos_por_mes") or []
    total = int(summary.get("total_obitos") or 0)
    main = "Série mensal de óbitos por acidentes de transporte terrestre"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} óbitos"
    footer = (
        "Fonte: SIM/DATASUS (CID-10 V01\u2013V89), mesma API do sistema.\n"
        "Competência baseada na data do óbito (DTOBITO), não na data do sinistro."
    )
    if not meses:
        return _draw_empty(fig, main, subtitle, "Sem observações mensais no recorte.", footer)

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.22, top=0.80)
    _draw_header(fig, main, subtitle)

    vals = [int(p.get("total", 0)) for p in meses]
    xs = np.arange(len(vals))
    if len(vals) <= 18:
        peak_i = int(np.argmax(vals))
        colors = [ORANGE if i == peak_i else BLUE for i in range(len(vals))]
        ax.bar(xs, vals, color=colors, width=0.64)
        mx = max(vals) or 1
        for i, v in enumerate(vals):
            ax.text(i, v + mx * 0.025, fmt_br(v), ha="center", va="bottom", fontsize=9.2)
        labels = [
            MONTHS_PT[int(str(p["competencia"])[5:7]) - 1]
            if len(meses) == 12 and len(str(p.get("competencia", ""))) >= 7
            else str(p.get("competencia", ""))[:7]
            for p in meses
        ]
        ax.set_xticks(xs, labels, rotation=0 if len(vals) <= 12 else 30)
        ax.set_ylim(0, mx * 1.22)
    else:
        ax.plot(xs, vals, color=BLUE, lw=1.6)
        peak_i = int(np.argmax(vals))
        ax.scatter([peak_i], [vals[peak_i]], color=ORANGE, s=48, zorder=4)
        offset = (-42, 14) if peak_i > 0.75 * len(vals) else (28, 8)
        align = "right" if peak_i > 0.75 * len(vals) else "left"
        ax.annotate(
            f"Pico: {str(meses[peak_i].get('competencia', ''))[:7]}\n{fmt_br(vals[peak_i])} óbitos",
            (peak_i, vals[peak_i]),
            xytext=offset,
            textcoords="offset points",
            arrowprops={"arrowstyle": "-", "color": GRAY},
            fontsize=9.5,
            ha=align,
        )
        step = max(1, len(meses) // 8)
        tick_idx = list(range(0, len(meses), step))
        if tick_idx[-1] != len(meses) - 1:
            tick_idx.append(len(meses) - 1)
        ax.set_xticks(tick_idx, [str(meses[i].get("competencia", ""))[:7] for i in tick_idx])
        ax.set_ylim(0, max(vals) * 1.24 if max(vals) > 0 else 1)

    ax.set_ylabel("Óbitos no mês")
    _style_axis(ax, "y")
    _draw_source(fig, footer)
    return fig


def _build_painel_evolucao_anual(summary: dict[str, Any], filters: dict[str, Any]) -> Figure:
    fig = _new_figure((8.6, 4.8))
    anos = summary.get("obitos_por_ano") or []
    total = int(summary.get("total_obitos") or 0)
    main = "Evolução anual dos óbitos por acidentes de transporte terrestre"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} óbitos"
    footer = (
        "Fonte: SIM/DATASUS (CID-10 V01\u2013V89), mesma API do sistema.\n"
        "Contagens absolutas anuais consolidadas por município e data do óbito."
    )
    if len(anos) < 2:
        return _draw_empty(
            fig,
            main,
            subtitle,
            (
                "Série suprimida: o recorte possui menos de dois anos. "
                "Remova o filtro de ano único para visualizar a evolução."
            ),
            footer,
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.22, top=0.80)
    _draw_header(fig, main, subtitle)

    xs = [int(r["ano"]) for r in anos]
    vals = [int(r["total"]) for r in anos]
    ax.plot(xs, vals, "o-", color=BLUE, lw=2.0, ms=4.5)
    peak_i = int(np.argmax(vals))
    ax.scatter([xs[peak_i]], [vals[peak_i]], color=ORANGE, s=62, zorder=4)
    ax.annotate(
        f"{xs[peak_i]}: {fmt_br(vals[peak_i])}",
        (xs[peak_i], vals[peak_i]),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center",
        color=ORANGE,
        fontsize=9.8,
    )
    ax.set_xticks(xs)
    if len(xs) > 10:
        ax.tick_params(axis="x", rotation=30)
    ax.set_ylabel("Óbitos")
    ax.set_ylim(0, max(vals) * 1.22 if max(vals) > 0 else 1)
    _style_axis(ax, "y")
    _draw_source(fig, footer)
    return fig


def _build_horizontal_distribution(
    rows: list[dict[str, Any]],
    label_key: str,
    value_key: str,
    total: int,
    main: str,
    filters: dict[str, Any],
    xlabel: str = "Óbitos",
    show_pct: bool = True,
    highlight_top: bool = False,
) -> Figure:
    h = max(4.6, 2.2 + 0.42 * len(rows))
    fig = _new_figure((8.8, min(h, 8.2)))
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} óbitos"
    footer = (
        "Fonte: SIM/DATASUS (CID-10 V01\u2013V89), mesma API do sistema.\n"
        "Contagens absolutas por município e data do óbito."
    )
    if not rows:
        return _draw_empty(
            fig, main, subtitle, "Sem dados disponíveis para o recorte selecionado.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.28, right=0.94, bottom=0.18, top=0.82)
    _draw_header(fig, main, subtitle)

    vals = [float(r.get(value_key) or 0) for r in rows]
    labels = [textwrap.fill(str(r.get(label_key, "N/D")), 28) for r in rows]
    y = np.arange(len(rows))
    colors = [ORANGE if (highlight_top and i == 0) else BLUE for i in range(len(rows))]
    ax.barh(y, vals, color=colors, height=0.62)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    mx = max(vals) if vals else 1.0
    ax.set_xlim(0, mx * 1.28)
    for i, v in enumerate(vals):
        if show_pct and total > 0:
            pct = 100.0 * v / total
            txt = f"{fmt_br(v)} ({fmt_br(pct, 1)}%)"
        else:
            txt = fmt_br(v, 1 if not float(v).is_integer() else 0)
        ax.text(v + mx * 0.02, i, txt, va="center", fontsize=9.5)

    ax.set_xlabel(xlabel)
    _style_axis(
        ax,
        "x",
        decimals=0 if all(float(v).is_integer() for v in vals) else 1,
        integer=all(float(v).is_integer() for v in vals),
    )
    _draw_source(fig, footer)
    return fig


def _build_painel_sexo(summary: dict[str, Any], filters: dict[str, Any]) -> Figure:
    fig = _new_figure((7.6, 4.9))
    rows = summary.get("obitos_por_sexo") or []
    total = int(summary.get("total_obitos") or 0)
    main = "Distribuição de óbitos por sexo registrado"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} óbitos"
    footer = (
        "Fonte: SIM/DATASUS (CID-10 V01\u2013V89), mesma API do sistema.\n"
        "Inclui categoria Ignorado quando presente na declaração de óbito."
    )
    if not rows:
        return _draw_empty(
            fig, main, subtitle, "Sem dados disponíveis para o recorte selecionado.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.13, right=0.95, bottom=0.20, top=0.80)
    _draw_header(fig, main, subtitle)

    vals = [int(r.get("total", 0)) for r in rows]
    labels = [str(r.get("sexo", "N/D")) for r in rows]
    colors = [BLUE, ORANGE, GRAY][: len(rows)]
    x = np.arange(len(rows))
    ax.bar(x, vals, color=colors, width=0.5)
    ax.set_xticks(x, labels)
    mx = max(vals) or 1
    ax.set_ylim(0, mx * 1.28)
    for i, v in enumerate(vals):
        pct = (100.0 * v / total) if total > 0 else 0.0
        ax.text(
            i,
            v + mx * 0.03,
            f"{fmt_br(v)}\n({fmt_br(pct, 1)}%)",
            ha="center",
            va="bottom",
            fontsize=10.5,
        )
    ax.set_ylabel("Óbitos")
    _style_axis(ax, "y")
    _draw_source(fig, footer)
    return fig


def _build_painel_ranking_municipios(
    municipios_resp: dict[str, Any], filters: dict[str, Any], ordenar_por: str = "obitos"
) -> Figure:
    rows_raw = list(municipios_resp.get("municipios") or [])
    if ordenar_por == "taxa_100mil":
        rows = [r for r in rows_raw if r.get("taxa_obitos_100mil") is not None]
        rows.sort(key=lambda r: float(r["taxa_obitos_100mil"]), reverse=True)
        rows = rows[:10]
        value_key = "taxa_obitos_100mil"
        xlabel = "Óbitos por 100 mil habitantes"
        main = "Dez municípios com maior taxa de mortalidade por 100 mil hab."
        show_pct = False
    elif ordenar_por == "taxa_veicular":
        rows = [r for r in rows_raw if r.get("taxa_obitos_10mil_veiculos") is not None]
        rows.sort(key=lambda r: float(r["taxa_obitos_10mil_veiculos"]), reverse=True)
        rows = rows[:10]
        value_key = "taxa_obitos_10mil_veiculos"
        xlabel = "Óbitos por 10 mil veículos (SENATRAN)"
        main = "Dez municípios com maior taxa de mortalidade por 10 mil veículos"
        show_pct = False
    else:
        rows = sorted(rows_raw, key=lambda r: int(r.get("obitos", 0)), reverse=True)[:10]
        value_key = "obitos"
        xlabel = "Óbitos no recorte"
        main = "Dez municípios com maior número absoluto de óbitos"
        show_pct = False

    formatted = [
        {
            "rotulo": f"{r.get('municipio', '')} ({r.get('uf', '')})",
            value_key: r.get(value_key, 0),
        }
        for r in rows
    ]
    total = sum(int(r.get("obitos", 0)) for r in rows_raw)
    return _build_horizontal_distribution(
        formatted,
        "rotulo",
        value_key,
        total,
        main,
        filters,
        xlabel=xlabel,
        show_pct=show_pct,
        highlight_top=True,
    )


# ---------------------------------------------------------------------------
# 2. Consulta Municipal — Figura 5
# ---------------------------------------------------------------------------


def _build_municipio_serie(detail: dict[str, Any], filters: dict[str, Any]) -> Figure:
    fig = _new_figure((8.6, 5.1))
    mun = detail.get("municipio") or detail.get("cod_mun_ibge") or "Município"
    uf = detail.get("uf") or ""
    ano = filters.get("ano")
    dim = "residência" if detail.get("dimensao") == "residencia" else "ocorrência"
    main = f"{mun} ({uf}) — {ano}" if ano else f"{mun} ({uf}) — 2010\u20132024"
    subtitle = f"Óbitos por município de {dim} e denominadores do mesmo recorte"
    footer = (
        "Fonte: SIM/DATASUS; população IBGE; frota SENATRAN (dezembro do mesmo ano).\n"
        "Taxas calculadas apenas quando há denominador pareado; não medem exposição individual."
    )

    serie = detail.get("serie_mensal") or []
    if not serie:
        return _draw_empty(
            fig, main, subtitle, "Sem série mensal para o município no período.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.10, right=0.97, bottom=0.23, top=0.69)
    _draw_header(fig, main, subtitle)

    total = int(detail.get("total_obitos") or 0)
    pop = detail.get("populacao")
    frota = detail.get("frota_total")
    taxa100 = detail.get("taxa_obitos_100mil")
    taxa10k = detail.get("taxa_obitos_10mil_veiculos")

    kpi_line_1 = (
        f"{fmt_br(total)} óbitos    |    "
        f"População: {fmt_br(pop) if pop is not None else 'N/D'}    |    "
        f"Frota: {fmt_br(frota) if frota is not None else 'N/D'}"
    )
    t100 = f"{fmt_br(taxa100, 1)} por 100 mil hab." if taxa100 is not None else "Taxa/100 mil: N/D"
    t10k = (
        f"{fmt_br(taxa10k, 2)} por 10 mil veículos"
        if taxa10k is not None
        else "Taxa/10 mil veíc.: N/D"
    )
    kpi_line_2 = f"{t100}    |    {t10k}"
    fig.text(0.06, 0.805, kpi_line_1, fontsize=11.4, color=INK)
    fig.text(0.06, 0.745, kpi_line_2, fontsize=10.8, color=MUTED)

    vals = [int(p.get("obitos", 0)) for p in serie]
    xs = np.arange(len(vals))
    peak_i = int(np.argmax(vals))
    if len(vals) <= 18:
        colors = [ORANGE if i == peak_i else BLUE for i in range(len(vals))]
        ax.bar(xs, vals, color=colors, width=0.64)
        mx = max(vals) or 1
        for i, v in enumerate(vals):
            ax.text(i, v + mx * 0.03, fmt_br(v), ha="center", va="bottom", fontsize=9.8)
        labels = [
            MONTHS_PT[int(str(p["competencia"])[5:7]) - 1]
            if len(serie) == 12 and len(str(p.get("competencia", ""))) >= 7
            else str(p.get("competencia", ""))[:7]
            for p in serie
        ]
        ax.set_xticks(xs, labels, rotation=0 if len(vals) <= 12 else 30)
        ax.set_ylim(0, mx * 1.24)
    else:
        ax.plot(xs, vals, color=BLUE, lw=1.6)
        ax.scatter([peak_i], [vals[peak_i]], color=ORANGE, s=46, zorder=4)
        step = max(1, len(serie) // 8)
        tick_idx = list(range(0, len(serie), step))
        ax.set_xticks(tick_idx, [str(serie[i].get("competencia", ""))[:7] for i in tick_idx])
        ax.set_ylim(0, max(vals) * 1.24 if max(vals) > 0 else 1)

    ax.set_ylabel("Óbitos")
    _style_axis(ax, "y")
    _draw_source(fig, footer)
    return fig


# ---------------------------------------------------------------------------
# 3. Dimensão Temporal — Figuras 6, 7, 13 + individuais
# ---------------------------------------------------------------------------


def _build_temporal_serie_mensal(
    serie: dict[str, Any], filters: dict[str, Any], modo: str = "obitos"
) -> Figure:
    fig = _new_figure((8.8, 4.9))
    pts = serie.get("pontos") or []
    is_daily = modo == "media_diaria"
    main = (
        "Média diária de óbitos por mês do calendário"
        if is_daily
        else "Série mensal de óbitos por acidentes de transporte terrestre"
    )
    subtitle = (
        f"{_describe_scope(filters)} | {fmt_br(int(serie.get('total_obitos') or 0))} registros"
    )
    footer = (
        "Fonte: SIM/DATASUS, mesma API do sistema (filtros científicos da Silver contratual).\n"
        "Média diária = óbitos no mês ÷ dias civis do mês. Data registrada refere-se ao óbito."
    )
    if not pts:
        return _draw_empty(fig, main, subtitle, "Sem dados temporais no recorte.", footer)

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.22, top=0.80)
    _draw_header(fig, main, subtitle)

    vals = [
        float(p["obitos"]) / max(1, int(p.get("dias_no_mes") or 30))
        if is_daily
        else float(p["obitos"])
        for p in pts
    ]
    xs = np.arange(len(vals))
    peak_i = int(np.argmax(vals))
    if len(vals) <= 18:
        colors = [ORANGE if i == peak_i else BLUE for i in range(len(vals))]
        ax.bar(xs, vals, color=colors, width=0.64)
        mx = max(vals) or 1
        for i, v in enumerate(vals):
            ax.text(
                i,
                v + mx * 0.025,
                fmt_br(v, 2 if is_daily else 0),
                ha="center",
                va="bottom",
                fontsize=8.8,
            )
        ax.set_xticks(
            xs, [str(p["competencia"])[:7] for p in pts], rotation=30 if len(vals) > 12 else 0
        )
        ax.set_ylim(0, mx * 1.24)
    else:
        ax.plot(xs, vals, color=BLUE, lw=1.5)
        ax.scatter([peak_i], [vals[peak_i]], color=ORANGE, s=46, zorder=4)
        offset = (-45, 16) if peak_i > 0.75 * len(vals) else (32, 8)
        align = "right" if peak_i > 0.75 * len(vals) else "left"
        unit = "óbitos/dia" if is_daily else "óbitos"
        peak_val_txt = fmt_br(vals[peak_i], 2 if is_daily else 0)
        ax.annotate(
            f"Pico: {str(pts[peak_i]['competencia'])[:7]}\n{peak_val_txt} {unit}",
            (peak_i, vals[peak_i]),
            xytext=offset,
            textcoords="offset points",
            arrowprops={"arrowstyle": "-", "color": GRAY},
            fontsize=9.5,
            ha=align,
        )
        step = max(1, len(pts) // 7)
        tick_idx = list(range(0, len(pts), step))
        if tick_idx[-1] != len(pts) - 1:
            tick_idx.append(len(pts) - 1)
        ax.set_xticks(tick_idx, [str(pts[i]["competencia"])[:7] for i in tick_idx])
        ax.set_ylim(0, max(vals) * 1.24 if max(vals) > 0 else 1)

    ax.set_ylabel("Óbitos por dia" if is_daily else "Óbitos no mês")
    _style_axis(ax, "y", decimals=1 if is_daily else 0, integer=not is_daily)
    _draw_source(fig, footer)
    return fig


def _build_temporal_dia_semana(dia_semana: dict[str, Any], filters: dict[str, Any]) -> Figure:
    fig = _new_figure((8.6, 5.1))
    dist = dia_semana.get("distribuicao") or []
    total = int(dia_semana.get("total_obitos") or 0)
    main = "Média diária de óbitos por dia da semana"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} registros"
    footer = (
        "Fonte: SIM/DATASUS, mesma API do sistema; filtros científicos da Silver contratual.\n"
        "Média diária = óbitos ÷ número real de ocorrências de cada dia no calendário do período."
    )
    if not dist or total == 0:
        return _draw_empty(
            fig, main, subtitle, "Sem registros diários no recorte selecionado.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.25, top=0.80)
    _draw_header(fig, main, subtitle)

    means = [float(d["obitos"]) / max(1, int(d["dias_no_calendario"])) for d in dist]
    total_days = sum(max(1, int(d["dias_no_calendario"])) for d in dist)
    overall = total / total_days if total_days > 0 else 0.0

    ax.bar(
        range(len(means)), means, color=[BLUE] * 5 + [ORANGE] * max(0, len(means) - 5), width=0.6
    )
    ax.set_xticks(range(len(means)), WEEKDAYS_PT[: len(means)])
    ax.axhline(overall, color=GRAY, ls="--", lw=1.1)
    mx = max(means) or 1.0
    for i, v in enumerate(means):
        ax.text(i, v + mx * 0.025, fmt_br(v, 2), ha="center", va="bottom", fontsize=10)
    ax.set_ylabel("Óbitos por dia do calendário")
    ax.set_ylim(0, mx * 1.24)
    _style_axis(ax, "y", decimals=1, integer=False)
    fig.legend(
        handles=[
            Patch(color=BLUE, label="Segunda a sexta"),
            Patch(color=ORANGE, label="Sábado e domingo"),
            Line2D([0], [0], color=GRAY, ls="--", label=f"Média geral ({fmt_br(overall, 2)}/dia)"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.54, 0.11),
        ncol=3,
        fontsize=9.3,
    )
    _draw_source(fig, footer, y=0.01)
    return fig


def _build_temporal_combinado(
    serie: dict[str, Any], dia_semana: dict[str, Any], filters: dict[str, Any]
) -> Figure:
    fig = _new_figure((8.8, 7.9))
    pts = serie.get("pontos") or []
    dist = dia_semana.get("distribuicao") or []
    total = int(dia_semana.get("total_obitos") or serie.get("total_obitos") or 0)
    main = "Distribuição temporal dos óbitos por acidentes de trânsito"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} registros"
    footer = (
        "Fonte: SIM/DATASUS, mesma API do sistema; filtros científicos da Silver contratual.\n"
        "Média diária = óbitos ÷ número real de cada dia da semana no calendário do período.\n"
        "A data registrada é a do óbito, que pode diferir da data do sinistro."
    )
    if not pts or not dist:
        return _draw_empty(
            fig, main, subtitle, "Sem dados suficientes para composição temporal.", footer
        )

    ax_a, ax_b = fig.subplots(2, 1, gridspec_kw={"height_ratios": [1.1, 1.0]})
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.20, top=0.85, hspace=0.62)
    _draw_header(fig, main, subtitle)

    # (a) Série mensal
    vals = [int(p["obitos"]) for p in pts]
    xs = np.arange(len(vals))
    peak = int(np.argmax(vals))
    ax_a.plot(xs, vals, color=BLUE, lw=1.5)
    ax_a.scatter([peak], [vals[peak]], color=ORANGE, s=44, zorder=4)
    offset, align = ((-45, 18), "right") if peak > 0.75 * len(vals) else ((34, 6), "left")
    ax_a.annotate(
        f"Pico: {str(pts[peak]['competencia'])[:7]}\n{fmt_br(vals[peak])} óbitos",
        (peak, vals[peak]),
        xytext=offset,
        textcoords="offset points",
        arrowprops={"arrowstyle": "-", "color": GRAY},
        fontsize=9.5,
        ha=align,
    )
    step = max(1, len(pts) // 6)
    tick_idx = list(range(0, len(pts), step))
    if tick_idx[-1] != len(pts) - 1:
        tick_idx.append(len(pts) - 1)
    ax_a.set_xticks(tick_idx, [str(pts[i]["competencia"])[:7] for i in tick_idx])
    ax_a.set_ylabel("Óbitos no mês")
    ax_a.set_ylim(0, max(vals) * 1.24 if max(vals) > 0 else 1)
    ax_a.set_title("(a) Série mensal", loc="left", pad=12)
    _style_axis(ax_a, "y")

    # (b) Média diária por dia da semana
    means = [float(d["obitos"]) / max(1, int(d["dias_no_calendario"])) for d in dist]
    total_days = sum(max(1, int(d["dias_no_calendario"])) for d in dist)
    overall = total / total_days if total_days > 0 else 0.0
    ax_b.bar(
        range(len(means)), means, color=[BLUE] * 5 + [ORANGE] * max(0, len(means) - 5), width=0.62
    )
    ax_b.set_xticks(range(len(means)), WEEKDAYS_PT[: len(means)])
    ax_b.axhline(overall, color=GRAY, ls="--", lw=1.0)
    mx = max(means) or 1.0
    for i, v in enumerate(means):
        ax_b.text(i, v + mx * 0.025, fmt_br(v, 2), ha="center", va="bottom", fontsize=10)
    ax_b.set_ylabel("Óbitos por dia do calendário")
    ax_b.set_ylim(0, mx * 1.25)
    ax_b.set_title("(b) Média diária por dia da semana", loc="left", pad=12)
    _style_axis(ax_b, "y", decimals=1, integer=False)

    fig.legend(
        handles=[
            Patch(color=BLUE, label="Segunda a sexta"),
            Patch(color=ORANGE, label="Sábado e domingo"),
            Line2D([0], [0], color=GRAY, ls="--", label="Média de todos os dias"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.55, 0.095),
        ncol=3,
        fontsize=9.3,
    )
    _draw_source(fig, footer, y=0.008)
    return fig


def _build_temporal_sazonalidade(serie: dict[str, Any], filters: dict[str, Any]) -> Figure:
    """Figura 6 — Comparação dos 12 meses do calendário: total mensal vs média diária ajustada."""
    fig = _new_figure((9.2, 5.2))
    pts = serie.get("pontos") or []
    total = int(serie.get("total_obitos") or 0)
    main = "Sazonalidade mensal: contagem bruta vs. média diária ajustada"
    subtitle = f"{_describe_scope(filters)} | {fmt_br(total)} óbitos"
    footer = (
        "Fonte: SIM/DATASUS, mesma API do sistema.\n"
        "Média diária divide o somatório de cada mês civil pelo total real de dias do calendário "
        "no recorte (corrige meses de 28/29/30/31 dias)."
    )
    if not pts:
        return _draw_empty(
            fig, main, subtitle, "Sem dados mensais para análise de sazonalidade.", footer
        )

    obitos_mes: dict[int, int] = defaultdict(int)
    dias_mes: dict[int, int] = defaultdict(int)
    for p in pts:
        comp = str(p.get("competencia", ""))
        if len(comp) < 7:
            continue
        ano_i = int(comp[:4])
        mes_i = int(comp[5:7])
        obitos_mes[mes_i] += int(p.get("obitos", 0))
        dias_mes[mes_i] += int(p.get("dias_no_mes") or calendar.monthrange(ano_i, mes_i)[1])

    ax_a, ax_b = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.09, right=0.97, bottom=0.22, top=0.80, wspace=0.28)
    _draw_header(fig, main, subtitle)

    xs = np.arange(12)
    totals = [obitos_mes.get(m, 0) for m in range(1, 13)]
    daily = [
        (obitos_mes.get(m, 0) / dias_mes[m]) if dias_mes.get(m, 0) > 0 else 0.0
        for m in range(1, 13)
    ]

    peak_tot = int(np.argmax(totals)) if any(totals) else 0
    peak_day = int(np.argmax(daily)) if any(daily) else 0

    ax_a.bar(xs, totals, color=[ORANGE if i == peak_tot else BLUE for i in range(12)], width=0.64)
    ax_a.set_xticks(xs, MONTHS_PT, rotation=30)
    ax_a.set_ylabel("Total acumulado de óbitos")
    ax_a.set_ylim(0, max(totals) * 1.22 if max(totals) > 0 else 1)
    ax_a.set_title("(a) Contagem acumulada por mês", loc="left", pad=10)
    _style_axis(ax_a, "y")

    ax_b.bar(xs, daily, color=[ORANGE if i == peak_day else BLUE for i in range(12)], width=0.64)
    ax_b.set_xticks(xs, MONTHS_PT, rotation=30)
    ax_b.set_ylabel("Óbitos por dia do calendário")
    ax_b.set_ylim(0, max(daily) * 1.22 if max(daily) > 0 else 1)
    ax_b.set_title("(b) Média diária ajustada (dias civis)", loc="left", pad=10)
    _style_axis(ax_b, "y", decimals=1, integer=False)

    _draw_source(fig, footer, y=0.012)
    return fig


def _build_temporal_outliers(outliers: dict[str, Any], filters: dict[str, Any]) -> Figure:
    """Figura 13 — Concentração temporal (dumbbell dia/mês + volume anual)."""
    cases = list((outliers.get("municipios") or [])[:10])
    fig = _new_figure((10.0, max(5.2, 2.6 + 0.48 * max(1, len(cases)))))
    min_ob = (outliers.get("filtros") or {}).get("min_obitos", 5)
    main = "Municípios com concentração temporal de óbitos"
    subtitle = f"{_describe_scope(filters)} | até 10 casos | mínimo de {min_ob} óbitos no ano"
    footer = (
        "Fonte: SIM/DATASUS, mesma API do sistema. "
        "Ordenação por concentração diária e total anual.\n"
        "Regra automática 'evento_unico': ≥ 50% dos óbitos no mesmo dia; "
        "não comprova um único sinistro.\n"
        "Rótulos distintos em ordem dia / mês. Círculos sobrepostos indicam participações iguais."
    )
    if not cases:
        return _draw_empty(
            fig,
            main,
            subtitle,
            "Nenhum município com concentração temporal relevante no recorte.",
            footer,
        )

    ax_a, ax_b = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.65, 1.0]})
    fig.subplots_adjust(left=0.30, right=0.97, bottom=0.24, top=0.82, wspace=0.24)
    _draw_header(fig, main, subtitle)

    y = np.arange(len(cases))
    day = [float(r["share_dia_pico"]) * 100.0 for r in cases]
    month = [float(r["share_mes_pico"]) * 100.0 for r in cases]
    labs = [f"{r['municipio']} ({r['uf']})\n{r['ano']} · n = {r['obitos_ano']}" for r in cases]

    ax_a.hlines(y, day, month, color="#999999", lw=1.0)
    ax_a.scatter(month, y, s=62, facecolors="white", edgecolors=BLUE, lw=1.5, zorder=3)
    ax_a.scatter(day, y, s=28, color=ORANGE, zorder=4)
    ax_a.set_yticks(y, labs, fontsize=10.2)
    ax_a.invert_yaxis()
    lo_x = max(0, min([*day, 45]) - 5)
    ax_a.set_xlim(lo_x, 114)
    ax_a.xaxis.set_major_formatter(FuncFormatter(lambda x, _p: f"{int(x)}%"))
    ax_a.grid(axis="x")
    ax_a.set_axisbelow(True)
    ax_a.set_xlabel("Participação no total anual")
    ax_a.set_title("(a) Concentração no pico", loc="left", pad=12, fontsize=11.5)
    for i, v in enumerate(day):
        lbl = (
            f"{fmt_br(v, 1)}%"
            if abs(v - month[i]) < 0.05
            else f"{fmt_br(v, 1)} / {fmt_br(month[i], 1)}%"
        )
        ax_a.text(max(v, month[i]) + 1.4, i, lbl, va="center", fontsize=8.8)

    vols = [int(r["obitos_ano"]) for r in cases]
    mx_v = max(vols) or 1
    ax_b.barh(y, vols, color=BLUE, height=0.55)
    ax_b.set_ylim(ax_a.get_ylim())
    ax_b.set_yticks([])
    ax_b.set_xlim(0, mx_v * 1.24)
    ax_b.grid(axis="x")
    ax_b.set_axisbelow(True)
    ax_b.xaxis.set_major_locator(MaxNLocator(4, integer=True))
    ax_b.set_xlabel("Óbitos no ano")
    ax_b.set_title("(b) Volume de registros", loc="left", pad=12, fontsize=11.5)
    for i, v in enumerate(vols):
        ax_b.text(v + mx_v * 0.025, i, fmt_br(v), va="center", fontsize=9.8)

    fig.legend(
        handles=[
            Line2D(
                [0],
                [0],
                marker="o",
                ls="",
                markerfacecolor="white",
                markeredgecolor=BLUE,
                label="Mês de maior contagem",
            ),
            Line2D([0], [0], marker="o", ls="", color=ORANGE, label="Dia de maior contagem"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.58, 0.12),
        ncol=2,
        fontsize=10,
    )
    _draw_source(fig, footer, y=0.008)
    return fig


# ---------------------------------------------------------------------------
# 4. Cartografia em EPSG:5880 — Mapas Coropléticos (Figs. 9 e 10) e Fluxos (Fig. 11)
# ---------------------------------------------------------------------------


def _draw_map_furniture(
    ax: Any,
    bounds: tuple[float, float, float, float],
    anchor_lonlat: tuple[float, float],
    scale_km: int | None = None,
) -> None:
    xmin, ymin, xmax, ymax = bounds
    dx = max(1.0, xmax - xmin)
    dy = max(1.0, ymax - ymin)
    ax.set_xlim(xmin - 0.03 * dx, xmax + 0.03 * dx)
    ax.set_ylim(ymin - 0.05 * dy, ymax + 0.04 * dy)
    ax.axis("off")
    ax.set_aspect("equal")

    # Seta de Norte geográfico real na projeção EPSG:5880.
    vx, vy = north_unit_vector(anchor_lonlat[0], anchor_lonlat[1])
    nx = xmax - 0.065 * dx
    ny = ymax - 0.12 * dy
    nlen = dy * 0.068
    ax.annotate(
        "",
        xy=(nx + vx * nlen, ny + vy * nlen),
        xytext=(nx, ny),
        arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.15},
    )
    ax.text(
        nx + vx * nlen,
        ny + vy * nlen + dy * 0.015,
        "N",
        ha="center",
        va="bottom",
        fontsize=10.5,
        color=INK,
    )

    # Barra de escala métrica em km.
    bar_km = scale_km or choose_scale_bar_km(dx)
    bar_m = bar_km * 1000.0
    sx = xmin + 0.04 * dx
    sy = ymin + 0.025 * dy
    ax.plot([sx, sx + bar_m], [sy, sy], color=INK, lw=1.8)
    ax.plot([sx, sx], [sy - dy * 0.008, sy + dy * 0.008], color=INK, lw=1.0)
    ax.plot([sx + bar_m, sx + bar_m], [sy - dy * 0.008, sy + dy * 0.008], color=INK, lw=1.0)
    ax.text(
        sx + bar_m / 2.0,
        sy + dy * 0.016,
        f"{fmt_br(bar_km)} km",
        ha="center",
        va="bottom",
        fontsize=9.2,
        color=INK,
    )


def _collection_bounds(features: list[ProjectedFeature]) -> tuple[float, float, float, float]:
    xmin = min(f.bounds[0] for f in features)
    ymin = min(f.bounds[1] for f in features)
    xmax = max(f.bounds[2] for f in features)
    ymax = max(f.bounds[3] for f in features)
    return xmin, ymin, xmax, ymax


def _build_mapa_coropletico(
    geojson: dict[str, Any],
    filters: dict[str, Any],
    escala: str = "relative",
    modo_cor: str = "classes_fixas",
) -> Figure:
    """Figuras 9 e 10 — Mapa coroplético municipal em projeção SIRGAS 2000 (EPSG:5880)."""
    fig = _new_figure((7.8, 7.8))
    scope = _describe_scope(filters)
    if escala == "vehicle_rate":
        metric_key = "taxa_obitos_10mil_veiculos"
        metric_label = "Óbitos por 10 mil veículos"
        main = "Mortalidade por frota de veículos por município"
    elif escala == "total":
        metric_key = "valor"
        metric_label = "Óbitos absolutos no recorte"
        main = "Contagem absoluta de óbitos por município"
    else:
        metric_key = "taxa_obitos_100mil"
        metric_label = "Óbitos por 100 mil habitantes"
        main = (
            f"Mortalidade de {filters['tipo_veiculo'].lower()} por município"
            if filters.get("tipo_veiculo")
            else "Mortalidade no trânsito por município"
        )

    footer = (
        "Fonte: SIM/DATASUS, população IBGE e malha municipal IBGE usada pelo sistema.\n"
        "Projeção SIRGAS 2000 / Brazil Polyconic (EPSG:5880). "
        "Sem registro ≠ taxa conhecida igual a zero."
    )

    projected = project_feature_collection(geojson)
    if not projected:
        return _draw_empty(
            fig, main, scope, "Malha geográfica vazia para o recorte selecionado.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.04, right=0.98, bottom=0.24, top=0.86)
    _draw_header(fig, main, scope)

    pos_feats: list[ProjectedFeature] = []
    pos_vals: list[float] = []
    miss_feats: list[ProjectedFeature] = []
    for pf in projected:
        raw = pf.properties.get(metric_key)
        has_data = pf.properties.get("has_data", True)
        val = None if raw is None else float(raw)
        if val is not None and val > 0 and has_data:
            pos_feats.append(pf)
            pos_vals.append(val)
        else:
            miss_feats.append(pf)

    # Fundo neutro de todos os polígonos.
    bg_patches = [PathPatch(pf.path) for pf in projected]
    ax.add_collection(
        PatchCollection(
            bg_patches, facecolor=MISSING_BG, edgecolor=MISSING_EDGE, linewidth=0.20, zorder=1
        )
    )

    if pos_feats:
        arr_vals = np.array(pos_vals, dtype=float)
        mn = float(arr_vals.min())
        mx = float(arr_vals.max())

        if modo_cor == "linear":
            cm = LinearSegmentedColormap.from_list("tcc_azul", ["#EEF4FC", BLUE, "#164B85"])
            vmax = mx if mx > mn else mn + 1.0
            norm = Normalize(vmin=mn, vmax=vmax)
            colors = [cm(norm(v)) for v in pos_vals]
            patches = [PathPatch(pf.path) for pf in pos_feats]
            ax.add_collection(
                PatchCollection(
                    patches, facecolors=colors, edgecolor="#BAC0C7", linewidth=0.20, zorder=2
                )
            )
            cax = fig.add_axes([0.18, 0.165, 0.64, 0.020])
            cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cm), cax=cax, orientation="horizontal")
            ticks = np.linspace(mn, vmax, 5)
            cb.set_ticks(ticks)
            cb.set_ticklabels([fmt_br(t, 1 if metric_key != "valor" else 0) for t in ticks])
            cb.ax.tick_params(labelsize=9.0)
            cb.set_label(f"{metric_label} — escala linear", fontsize=10.2)
            fig.legend(
                handles=[
                    Patch(
                        facecolor=MISSING_BG,
                        edgecolor="#AAAAAA",
                        hatch="////",
                        label="Sem registro no recorte",
                    )
                ],
                loc="lower center",
                bbox_to_anchor=(0.5, 0.065),
                fontsize=9.8,
            )

            # Destaque de outlier extremo quando o máximo supera 2,5x o p95 (ex.: caso Gavião).
            if len(arr_vals) >= 15 and mx > 2.5 * float(np.percentile(arr_vals, 95)):
                top_idx = int(np.argmax(arr_vals))
                top_pf = pos_feats[top_idx]
                px, py = top_pf.rep_point
                ax.scatter([px], [py], s=28, facecolor="none", edgecolor=ORANGE, lw=1.5, zorder=8)
                ax.annotate(
                    f"{top_pf.properties.get('municipio', '')}\n{fmt_br(mx, 1)}",
                    xy=(px, py),
                    xytext=(28, 18),
                    textcoords="offset points",
                    fontsize=9.8,
                    color="#A6421A",
                    arrowprops={"arrowstyle": "-", "color": ORANGE},
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 2},
                    zorder=9,
                )
        else:
            if metric_key == "taxa_obitos_100mil":
                bins = [0.0, 12.0, 18.0, 26.0, 39.0, max(mx + 1.0, 40.0)]
                labels = ["> 0 a < 12", "12 a < 18", "18 a < 26", "26 a < 39", "≥ 39"]
            else:
                qs = np.quantile(arr_vals, [0.2, 0.4, 0.6, 0.8])
                q_unique = sorted({float(q) for q in qs if q > 0})
                if len(q_unique) < 4:
                    step = max(mx / 5.0, 1.0)
                    bins = [0.0, step, 2 * step, 3 * step, 4 * step, mx + 1.0]
                else:
                    bins = [0.0, *q_unique[:4], mx + 1.0]
                dec = 0 if metric_key == "valor" else 1
                labels = [
                    f"> 0 a < {fmt_br(bins[1], dec)}",
                    f"{fmt_br(bins[1], dec)} a < {fmt_br(bins[2], dec)}",
                    f"{fmt_br(bins[2], dec)} a < {fmt_br(bins[3], dec)}",
                    f"{fmt_br(bins[3], dec)} a < {fmt_br(bins[4], dec)}",
                    f"≥ {fmt_br(bins[4], dec)}",
                ]
            cm = ListedColormap(MAP_PALETTE)
            norm = BoundaryNorm(bins, len(MAP_PALETTE))
            colors = [cm(norm(v)) for v in pos_vals]
            patches = [PathPatch(pf.path) for pf in pos_feats]
            ax.add_collection(
                PatchCollection(
                    patches, facecolors=colors, edgecolor="#8C9AA8", linewidth=0.20, zorder=2
                )
            )
            legend_handles = [
                Patch(facecolor=c, edgecolor="#999999", label=lbl)
                for c, lbl in zip(MAP_PALETTE, labels, strict=False)
            ]
            legend_handles.append(
                Patch(
                    facecolor=MISSING_BG,
                    edgecolor="#AAAAAA",
                    hatch="////",
                    label="Sem registro no recorte",
                )
            )
            fig.legend(
                handles=legend_handles,
                loc="lower center",
                bbox_to_anchor=(0.51, 0.075),
                ncol=3,
                fontsize=9.8,
                title=metric_label,
                title_fontsize=10.5,
            )

    if miss_feats:
        for pf in miss_feats:
            ax.add_patch(
                PathPatch(
                    pf.path,
                    facecolor=MISSING_BG,
                    edgecolor=MISSING_EDGE,
                    hatch="////",
                    linewidth=0.20,
                    zorder=3,
                )
            )

    bounds = _collection_bounds(projected)
    mid_lon = float(np.mean([f.rep_lonlat[0] for f in projected]))
    mid_lat = float(np.mean([f.rep_lonlat[1] for f in projected]))
    _draw_map_furniture(ax, bounds, (mid_lon, mid_lat))
    _draw_source(fig, footer, y=0.008)
    return fig


def _build_fluxos_mapa(
    fluxo: dict[str, Any], geojson: dict[str, Any], filters: dict[str, Any]
) -> Figure:
    """Figura 11 — Mapa de fluxos residência↔ocorrência + painel de barras horizontais."""
    fig = _new_figure((9.6, 5.9))
    alvo = fluxo.get("municipio_alvo") or {}
    alvo_nome = str(alvo.get("municipio") or filters.get("municipio") or "Município")
    alvo_uf = str(alvo.get("uf") or "")
    direcao = str(fluxo.get("direcao") or "origens")
    total = int(fluxo.get("total_obitos") or 0)
    prop_fora = float(fluxo.get("proporcao_fora") or 0.0) * 100.0
    ano = filters.get("ano")
    periodo = str(ano) if ano else "2010\u20132024"

    main = (
        f"Residência das vítimas com óbito em {alvo_nome} ({alvo_uf})"
        if direcao == "origens"
        else f"Local de ocorrência dos óbitos de residentes em {alvo_nome} ({alvo_uf})"
    )
    subtitle = f"{periodo} | {fmt_br(total)} óbitos | {fmt_br(prop_fora, 1)}% em outros municípios"
    footer = (
        "Fonte: SIM/DATASUS; geometrias IBGE da mesma API do sistema. Projeção EPSG:5880.\n"
        "Setas conectam residência e ocorrência do óbito; "
        "não representam rotas ou transferências.\n"
        "Largura das setas proporcional à raiz quadrada da contagem; valores exatos no painel (b)."
    )

    projected = project_feature_collection(geojson)
    if not projected:
        return _draw_empty(
            fig, main, subtitle, "Geometrias indisponíveis para o fluxo selecionado.", footer
        )

    ax_map, ax_bar = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.65, 1.0]})
    fig.subplots_adjust(left=0.04, right=0.97, bottom=0.19, top=0.77, wspace=0.34)
    _draw_header(fig, main, subtitle)

    target_feats = [pf for pf in projected if pf.properties.get("is_alvo")]
    all_flow_feats = [
        pf for pf in projected if pf.properties.get("has_flow") and not pf.properties.get("is_alvo")
    ]

    # Separa fluxos regionais dos extra-regionais muito distantes, evitando que
    # 1 registro em outra região (ex.: SP/GO) colapse o zoom do mapa regional.
    in_frame_flows: list[ProjectedFeature] = list(all_flow_feats)
    omitted_flows: list[ProjectedFeature] = []
    if target_feats and all_flow_feats:
        tx, ty = target_feats[0].rep_point
        dists = [math.hypot(pf.rep_point[0] - tx, pf.rep_point[1] - ty) for pf in all_flow_feats]
        if len(dists) >= 4:
            q75 = float(np.percentile(dists, 75))
            regional_radius = max(220_000.0, min(480_000.0, q75 * 2.3))
            in_frame_flows = [
                pf for pf, d in zip(all_flow_feats, dists, strict=False) if d <= regional_radius
            ]
            omitted_flows = [
                pf for pf, d in zip(all_flow_feats, dists, strict=False) if d > regional_radius
            ]
            if not in_frame_flows:
                in_frame_flows = list(all_flow_feats)
                omitted_flows = []

    if omitted_flows:
        ufs_omit = sorted(
            {str(pf.properties.get("uf", "")) for pf in omitted_flows if pf.properties.get("uf")}
        )
        ufs_txt = f" ({', '.join(ufs_omit)})" if ufs_omit else ""
        footer = (
            footer
            + f"\nNota espacial: {len(omitted_flows)} município(s) extra-regional(is){ufs_txt} "
            + "fora da janela do mapa para preservar legibilidade regional."
        )

    ax_map.add_collection(
        PatchCollection(
            [PathPatch(pf.path) for pf in projected],
            facecolor="#F5F5F5",
            edgecolor="#D8D8D8",
            linewidth=0.28,
            zorder=1,
        )
    )
    if in_frame_flows:
        ax_map.add_collection(
            PatchCollection(
                [PathPatch(pf.path) for pf in in_frame_flows],
                facecolor="#C7DCF5",
                edgecolor=BLUE,
                linewidth=0.65,
                zorder=2,
            )
        )
    if target_feats:
        ax_map.add_collection(
            PatchCollection(
                [PathPatch(pf.path) for pf in target_feats],
                facecolor=ORANGE,
                edgecolor="#A64520",
                linewidth=0.95,
                zorder=3,
            )
        )

    # Enquadramento focado no alvo + fluxos regionais com margens laterais para rótulos.
    sel = [*target_feats, *in_frame_flows] if (target_feats or in_frame_flows) else projected
    xmin, ymin, xmax, ymax = _collection_bounds(sel)
    raw_dx = max(40_000.0, xmax - xmin)
    dy = max(40_000.0, ymax - ymin)
    # Garante folga horizontal mínima em corredores norte-sul (ex.: caso Gavião).
    dx = max(raw_dx, dy * 0.68)
    cx_mid = 0.5 * (xmin + xmax)
    padded_bounds = (
        cx_mid - 1.06 * dx,
        ymin - 0.25 * dy,
        cx_mid + 1.12 * dx,
        ymax + 0.25 * dy,
    )
    bx0, by0, bx1, by1 = padded_bounds
    bdx = bx1 - bx0
    bdy = by1 - by0

    if target_feats:
        tx, ty = target_feats[0].rep_point
        ordered_flows = sorted(
            in_frame_flows,
            key=lambda pf: int(pf.properties.get("obitos", 0)),
            reverse=True,
        )
        # Setas para TODOS os municípios conectados visíveis na janela regional.
        for idx, pf in enumerate(ordered_flows):
            ox, oy = pf.rep_point
            ob = max(1, int(pf.properties.get("obitos", 1)))
            start, end = ((ox, oy), (tx, ty)) if direcao == "origens" else ((tx, ty), (ox, oy))
            rad = -0.18 if idx % 2 == 0 else 0.18
            ax_map.annotate(
                "",
                xy=end,
                xytext=start,
                arrowprops={
                    "arrowstyle": "-|>",
                    "connectionstyle": f"arc3,rad={rad}",
                    "color": BLUE,
                    "lw": 1.0 + math.sqrt(ob) * 0.42,
                    "alpha": 0.85,
                    "shrinkA": 2,
                    "shrinkB": 5,
                    "mutation_scale": 10,
                },
                zorder=5,
            )
            ax_map.scatter([ox], [oy], s=18, color=BLUE, edgecolor="white", lw=0.4, zorder=6)

        ax_map.scatter([tx], [ty], s=56, color=ORANGE, edgecolor="white", lw=0.8, zorder=7)

        # Rótulos externos anticolisão (esquerda/direita) com linhas-guia sutis.
        top_labels = ordered_flows[:6]
        left_items: list[tuple[float, float, str, bool]] = []
        right_items: list[tuple[float, float, str, bool]] = []
        for pf in top_labels:
            ox, oy = pf.rep_point
            nome = str(pf.properties.get("municipio", ""))
            uf_p = str(pf.properties.get("uf", ""))
            rot = f"{nome} ({uf_p})" if uf_p and uf_p != alvo_uf else nome
            if ox < tx:
                left_items.append((ox, oy, rot, False))
            else:
                right_items.append((ox, oy, rot, False))

        alvo_rot = f"{alvo_nome}\n({'local do óbito' if direcao == 'origens' else 'residência'})"
        if len(right_items) <= len(left_items):
            right_items.append((tx, ty, alvo_rot, True))
        else:
            left_items.append((tx, ty, alvo_rot, True))

        def _place_column(
            items: list[tuple[float, float, str, bool]],
            label_x: float,
            ha: str,
            y_top_margin: float,
        ) -> None:
            if not items:
                return
            items_sorted = sorted(items, key=lambda it: it[1])
            min_gap = bdy * 0.125
            ys_pos = [it[1] for it in items_sorted]
            for i in range(1, len(ys_pos)):
                if ys_pos[i] - ys_pos[i - 1] < min_gap:
                    ys_pos[i] = ys_pos[i - 1] + min_gap
            y_hi = by1 - bdy * y_top_margin
            y_lo = by0 + bdy * 0.16
            if ys_pos[-1] > y_hi:
                shift = ys_pos[-1] - y_hi
                ys_pos = [y - shift for y in ys_pos]
            if ys_pos[0] < y_lo:
                top_target = min(y_hi, y_lo + min_gap * max(1, len(ys_pos) - 1))
                ys_pos = list(np.linspace(y_lo, top_target, len(ys_pos)))

            for (px, py, texto, is_target), ly in zip(items_sorted, ys_pos, strict=False):
                ax_map.annotate(
                    texto,
                    xy=(px, py),
                    xytext=(label_x, ly),
                    textcoords="data",
                    ha=ha,
                    va="center",
                    fontsize=9.0 if not is_target else 9.4,
                    fontweight="semibold" if is_target else "normal",
                    color="#A6421A" if is_target else "#1D4F85",
                    arrowprops={
                        "arrowstyle": "-",
                        "color": ORANGE if is_target else "#7A8694",
                        "lw": 0.9 if is_target else 0.7,
                        "shrinkA": 2,
                        "shrinkB": 4,
                    },
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 1.3},
                    zorder=9 if is_target else 8,
                )

        _place_column(left_items, bx0 + bdx * 0.025, "left", y_top_margin=0.10)
        _place_column(right_items, bx1 - bdx * 0.025, "right", y_top_margin=0.22)

    anchor_ll = target_feats[0].rep_lonlat if target_feats else sel[0].rep_lonlat
    _draw_map_furniture(ax_map, padded_bounds, anchor_ll)
    fig.text(0.08, 0.81, "(a) Relação residência\u2013ocorrência", fontsize=11.5, color=INK)

    # (b) Barras horizontais das principais arestas
    arestas = list((fluxo.get("arestas") or [])[:10])
    if arestas:
        vals = [int(r.get("obitos", 0)) for r in arestas]
        labels = [
            textwrap.fill(f"{r.get('municipio', '')} ({r.get('uf', '')})", 19) for r in arestas
        ]
        y = np.arange(len(arestas))
        colors = [ORANGE if r.get("propria_municipio") else BLUE for r in arestas]
        ax_bar.barh(y, vals, color=colors, height=0.58)
        ax_bar.set_yticks(y, labels, fontsize=9.8)
        ax_bar.invert_yaxis()
        mx = max(vals) or 1
        ax_bar.set_xlim(0, mx * 1.42)
        for i, r in enumerate(arestas):
            v = int(r.get("obitos", 0))
            pct = float(r.get("participacao") or 0.0) * 100.0
            ax_bar.text(
                v + mx * 0.03, i, f"{fmt_br(v)} ({fmt_br(pct, 1)}%)", va="center", fontsize=9.5
            )
    ax_bar.set_xlabel("Óbitos")
    _style_axis(ax_bar, "x")
    panel_b_title = (
        "(b) Município de residência" if direcao == "origens" else "(b) Município de ocorrência"
    )
    fig.text(0.64, 0.81, panel_b_title, fontsize=11.5, color=INK)

    _draw_source(fig, footer, y=0.01)
    return fig


# ---------------------------------------------------------------------------
# 5. Catálogo de Proveniência (Figura 2) e Preliminares
# ---------------------------------------------------------------------------


def _build_catalogo_metadados(catalog: dict[str, Any]) -> Figure:
    """Figura 2 — Tabela editorial do catálogo de proveniência dos artefatos."""
    datasets = list(catalog.get("datasets") or [])
    fig = _new_figure((9.6, max(4.6, 2.2 + 0.42 * max(1, len(datasets)))))
    version = catalog.get("catalog_version") or "N/D"
    main = "Catálogo de proveniência dos artefatos"
    subtitle = f"Versão publicada: {version}"
    now_str = datetime.now().strftime("%d/%m/%Y")
    footer = (
        "Fonte: catálogo de metadados publicado pelo sistema; estados declarados pelo catálogo.\n"
        f"Contagens incluem todas as causas na Silver. Hashes abreviados. Consultado em {now_str}."
    )
    if not datasets:
        return _draw_empty(fig, main, subtitle, "Catálogo vazio.", footer)

    ax = fig.add_subplot(111)
    ax.axis("off")
    fig.subplots_adjust(left=0.04, right=0.98, bottom=0.16, top=0.84)
    _draw_header(fig, main, subtitle)

    table_rows = []
    for ds in datasets:
        q = ds.get("quality") or {}
        n = q.get("rows", q.get("features"))
        status = {"validated": "Validado", "partial": "Parcial", "preliminary": "Preliminar"}.get(
            str(ds.get("status", "")), str(ds.get("status", ""))
        )
        sha = str(ds.get("sha256") or "")
        table_rows.append(
            [
                _DATASET_LABELS.get(str(ds.get("id", "")), str(ds.get("id", ""))),
                fmt_br(n) if n is not None else "N/D",
                status,
                sha[:12] if sha else "N/D",
            ]
        )

    tbl = ax.table(
        cellText=table_rows,
        colLabels=["Artefato", "Registros /\nfeições", "Estado", "SHA-256\n(12 caracteres)"],
        cellLoc="left",
        colWidths=[0.38, 0.19, 0.15, 0.28],
        bbox=[0, 0, 1, 1],
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(10.5)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#D5D5D5")
        cell.set_linewidth(0.5)
        cell.PAD = 0.11
        if r == 0:
            cell.set_facecolor("#EEEEEE")
            cell.set_text_props(weight="bold", color=INK)
        else:
            cell.set_facecolor("white")
            if c == 2 and table_rows[r - 1][2] in ("Parcial", "Preliminar"):
                cell.set_text_props(color="#B94D1F", weight="bold")
            if c == 3:
                cell.set_text_props(fontfamily="DejaVu Sans Mono", fontsize=9.8)

    _draw_source(fig, footer, y=0.018)
    return fig


def _build_preliminares_comparacao(
    summary_prelim: dict[str, Any],
    summary_cons: dict[str, Any] | None,
    completude: dict[str, Any] | None,
    filters: dict[str, Any],
) -> Figure:
    """Comparação mensal: consolidado de referência vs preliminar (tracejado)."""
    fig = _new_figure((8.8, 5.2))
    ano = filters.get("ano") or 2025
    main = f"Óbitos preliminares ({ano}) vs. referência consolidada"
    total_prelim = fmt_br(int(summary_prelim.get("total_obitos") or 0))
    subtitle = f"{_describe_scope(filters)} | {total_prelim} registros preliminares"
    footer = (
        "Fonte: SIM preliminar (sujeito a revisão) vs. SIM consolidado (2024).\n"
        "A completude estimada é um sinal de maturidade da base, nunca um fator de correção."
    )

    prelim_by_mes = {
        int(str(r["competencia"])[5:7]): int(r["total"])
        for r in (summary_prelim.get("obitos_por_mes") or [])
        if len(str(r.get("competencia", ""))) >= 7
    }
    cons_by_mes = {
        int(str(r["competencia"])[5:7]): int(r["total"])
        for r in ((summary_cons or {}).get("obitos_por_mes") or [])
        if len(str(r.get("competencia", ""))) >= 7
    }
    if not prelim_by_mes and not cons_by_mes:
        return _draw_empty(
            fig, main, subtitle, "Sem dados preliminares disponíveis no recorte.", footer
        )

    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.24, top=0.80)
    _draw_header(fig, main, subtitle)

    xs = np.arange(12)
    cons_vals = [cons_by_mes.get(m, np.nan) for m in range(1, 13)]
    prelim_vals = [prelim_by_mes.get(m, np.nan) for m in range(1, 13)]

    if any(not math.isnan(v) for v in cons_vals):
        ax.plot(
            xs, cons_vals, "o-", color=BLUE, lw=2.0, ms=4, label="Consolidado 2024 (referência)"
        )
    if any(not math.isnan(v) for v in prelim_vals):
        ax.plot(
            xs,
            prelim_vals,
            "s--",
            color=ORANGE,
            lw=2.0,
            ms=4.5,
            label=f"Preliminar {ano} (cobertura parcial)",
        )

    ax.set_xticks(xs, MONTHS_PT)
    ax.set_ylabel("Óbitos no mês")
    finite = [v for v in (*cons_vals, *prelim_vals) if not math.isnan(v)]
    ax.set_ylim(0, max(finite) * 1.24 if finite and max(finite) > 0 else 1)
    _style_axis(ax, "y")

    comp_media = (summary_prelim.get("aviso_preliminar") or {}).get("completude_estimada")
    if comp_media is not None:
        ax.text(
            0.98,
            0.95,
            f"Completude média estimada: {fmt_br(float(comp_media) * 100, 1)}%",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9.8,
            color="#A6421A",
            bbox={"facecolor": "#FFF5EE", "edgecolor": ORANGE, "linewidth": 0.6, "pad": 4},
        )
    elif completude and completude.get("por_mes"):
        vals_c = [
            float(r["completude_estimada"])
            for r in completude["por_mes"]
            if r.get("completude_estimada") is not None
        ]
        if vals_c:
            ax.text(
                0.98,
                0.95,
                f"Completude média: {fmt_br(float(np.mean(vals_c)) * 100, 1)}%",
                transform=ax.transAxes,
                ha="right",
                va="top",
                fontsize=9.8,
                color="#A6421A",
                bbox={"facecolor": "#FFF5EE", "edgecolor": ORANGE, "linewidth": 0.6, "pad": 4},
            )

    fig.legend(loc="lower center", bbox_to_anchor=(0.54, 0.11), ncol=2, fontsize=9.5)
    _draw_source(fig, footer, y=0.01)
    return fig


# ---------------------------------------------------------------------------
# API pública de renderização (retorna bytes PNG/PDF/SVG)
# ---------------------------------------------------------------------------


def render_painel_sintese(
    summary: dict[str, Any],
    top_municipios: list[dict[str, Any]],
    filters: dict[str, Any],
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(
        _build_painel_sintese, summary, top_municipios, filters, fmt=fmt, dpi=dpi
    )


def render_painel_serie_mensal(
    summary: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_painel_serie_mensal, summary, filters, fmt=fmt, dpi=dpi)


def render_painel_evolucao_anual(
    summary: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_painel_evolucao_anual, summary, filters, fmt=fmt, dpi=dpi)


def render_painel_tipo_veiculo(
    summary: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(
        _build_horizontal_distribution,
        summary.get("obitos_por_tipo_veiculo") or [],
        "tipo_veiculo",
        "total",
        int(summary.get("total_obitos") or 0),
        "Óbitos por tipo de vítima (modal envolvido)",
        filters,
        highlight_top=True,
        fmt=fmt,
        dpi=dpi,
    )


def render_painel_faixa_etaria(
    summary: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(
        _build_horizontal_distribution,
        summary.get("obitos_por_faixa_etaria") or [],
        "faixa_etaria",
        "total",
        int(summary.get("total_obitos") or 0),
        "Óbitos por faixa etária (anos)",
        filters,
        fmt=fmt,
        dpi=dpi,
    )


def render_painel_sexo(
    summary: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_painel_sexo, summary, filters, fmt=fmt, dpi=dpi)


def render_painel_ranking_municipios(
    municipios_resp: dict[str, Any],
    filters: dict[str, Any],
    ordenar_por: str = "obitos",
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(
        _build_painel_ranking_municipios, municipios_resp, filters, ordenar_por, fmt=fmt, dpi=dpi
    )


def render_municipio_serie(
    detail: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_municipio_serie, detail, filters, fmt=fmt, dpi=dpi)


def render_temporal_serie_mensal(
    serie: dict[str, Any],
    filters: dict[str, Any],
    modo: str = "obitos",
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(_build_temporal_serie_mensal, serie, filters, modo, fmt=fmt, dpi=dpi)


def render_temporal_dia_semana(
    dia_semana: dict[str, Any],
    filters: dict[str, Any],
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(_build_temporal_dia_semana, dia_semana, filters, fmt=fmt, dpi=dpi)


def render_temporal_combinado(
    serie: dict[str, Any],
    dia_semana: dict[str, Any],
    filters: dict[str, Any],
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(_build_temporal_combinado, serie, dia_semana, filters, fmt=fmt, dpi=dpi)


def render_temporal_sazonalidade(
    serie: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_temporal_sazonalidade, serie, filters, fmt=fmt, dpi=dpi)


def render_temporal_outliers(
    outliers: dict[str, Any], filters: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_temporal_outliers, outliers, filters, fmt=fmt, dpi=dpi)


def render_mapa_coropletico(
    geojson: dict[str, Any],
    filters: dict[str, Any],
    escala: str = "relative",
    modo_cor: str = "classes_fixas",
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(
        _build_mapa_coropletico, geojson, filters, escala, modo_cor, fmt=fmt, dpi=dpi
    )


def render_fluxos_mapa(
    fluxo: dict[str, Any],
    geojson: dict[str, Any],
    filters: dict[str, Any],
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(_build_fluxos_mapa, fluxo, geojson, filters, fmt=fmt, dpi=dpi)


def render_catalogo_metadados(
    catalog: dict[str, Any], *, fmt: ExportFormat = "png", dpi: int = 360
) -> bytes:
    return _render_with_rc(_build_catalogo_metadados, catalog, fmt=fmt, dpi=dpi)


def render_preliminares_comparacao(
    summary_prelim: dict[str, Any],
    summary_cons: dict[str, Any] | None,
    completude: dict[str, Any] | None,
    filters: dict[str, Any],
    *,
    fmt: ExportFormat = "png",
    dpi: int = 360,
) -> bytes:
    return _render_with_rc(
        _build_preliminares_comparacao,
        summary_prelim,
        summary_cons,
        completude,
        filters,
        fmt=fmt,
        dpi=dpi,
    )
