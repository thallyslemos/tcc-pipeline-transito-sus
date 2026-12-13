"""Testes do motor de exportação acadêmica em Matplotlib (PNG 360 DPI, PDF e SVG)."""

from __future__ import annotations

import io
import math

import pytest
from backend.app import app
from backend.services import academic_figures as af
from backend.services.polyconic import (
    choose_scale_bar_km,
    north_unit_vector,
    project_feature_collection,
    project_lonlat,
)
from fastapi.testclient import TestClient
from PIL import Image


def _sample_geojson() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [-41.2, -14.9],
                            [-40.7, -14.9],
                            [-40.7, -14.6],
                            [-41.2, -14.6],
                            [-41.2, -14.9],
                        ]
                    ],
                },
                "properties": {
                    "cod_mun_ibge": "2933307",
                    "municipio": "Vitória da Conquista",
                    "uf": "BA",
                    "valor": 85,
                    "taxa_obitos_100mil": 22.9,
                    "taxa_obitos_10mil_veiculos": 4.2,
                    "has_data": True,
                    "is_alvo": True,
                    "has_flow": True,
                    "obitos": 50,
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [
                        [
                            [
                                [-40.6, -14.9],
                                [-40.1, -14.9],
                                [-40.1, -14.6],
                                [-40.6, -14.6],
                                [-40.6, -14.9],
                            ]
                        ]
                    ],
                },
                "properties": {
                    "cod_mun_ibge": "2903201",
                    "municipio": "Barra do Choça",
                    "uf": "BA",
                    "valor": 12,
                    "taxa_obitos_100mil": 31.5,
                    "taxa_obitos_10mil_veiculos": 6.1,
                    "has_data": True,
                    "is_alvo": False,
                    "has_flow": True,
                    "obitos": 12,
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [-41.7, -14.9],
                            [-41.3, -14.9],
                            [-41.3, -14.6],
                            [-41.7, -14.6],
                            [-41.7, -14.9],
                        ]
                    ],
                },
                "properties": {
                    "cod_mun_ibge": "2900000",
                    "municipio": "Sem Registro",
                    "uf": "BA",
                    "valor": 0,
                    "taxa_obitos_100mil": None,
                    "taxa_obitos_10mil_veiculos": None,
                    "has_data": False,
                    "is_alvo": False,
                    "has_flow": False,
                    "obitos": 0,
                },
            },
        ],
    }


def _assert_valid_png(data: bytes, expected_dpi: int = 360) -> None:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    img = Image.open(io.BytesIO(data))
    assert img.width > 400
    assert img.height > 200
    dpi = img.info.get("dpi")
    if dpi is not None:
        assert abs(dpi[0] - expected_dpi) < 3.0


def test_polyconic_origin_and_brazil_coordinates():
    x0, y0 = project_lonlat(-54.0, 0.0)
    assert math.isclose(x0, 5_000_000.0, abs_tol=1e-6)
    assert math.isclose(y0, 10_000_000.0, abs_tol=1e-6)

    # Salvador (BA): ~(-38.51, -12.97) -> leste do meridiano central, sul do Equador.
    xs, ys = project_lonlat(-38.51, -12.97)
    assert 6_500_000 < xs < 6_800_000
    assert 8_400_000 < ys < 8_700_000

    vx, vy = north_unit_vector(-40.84, -14.86)
    assert math.isclose(math.hypot(vx, vy), 1.0, abs_tol=1e-6)
    assert vy > 0.9

    assert choose_scale_bar_km(1_000_000) in (100, 200)
    assert choose_scale_bar_km(250_000) == 50


def test_polyconic_projects_polygon_multipolygon_and_holes():
    fc = _sample_geojson()
    fc["features"][0]["geometry"]["coordinates"].append(
        [
            [-41.0, -14.8],
            [-40.9, -14.8],
            [-40.9, -14.7],
            [-41.0, -14.7],
            [-41.0, -14.8],
        ]
    )
    projected = project_feature_collection(fc)
    assert len(projected) == 3
    for pf in projected:
        xmin, ymin, xmax, ymax = pf.bounds
        assert xmax > xmin
        assert ymax > ymin


def test_all_academic_figure_renderers_produce_valid_png_pdf_svg():
    filters = {"dimensao": "ocorrencia", "uf": "BA", "ano": 2024}
    summary = {
        "total_obitos": 240,
        "municipios": 42,
        "obitos_por_mes": [{"competencia": f"2024-{m:02d}", "total": 15 + m} for m in range(1, 13)],
        "obitos_por_ano": [
            {"ano": y, "total": 200 + i * 5} for i, y in enumerate(range(2018, 2025))
        ],
        "obitos_por_tipo_veiculo": [
            {"tipo_veiculo": "Motociclista", "total": 120},
            {"tipo_veiculo": "Automovel", "total": 70},
            {"tipo_veiculo": "Pedestre", "total": 50},
        ],
        "obitos_por_faixa_etaria": [
            {"faixa_etaria": "15-24", "total": 60},
            {"faixa_etaria": "25-39", "total": 110},
            {"faixa_etaria": "40-59", "total": 70},
        ],
        "obitos_por_sexo": [
            {"sexo": "Masculino", "total": 200},
            {"sexo": "Feminino", "total": 40},
        ],
    }
    municipios_resp = {
        "municipios": [
            {
                "cod_mun_ibge": "2933307",
                "municipio": "Vitória da Conquista",
                "uf": "BA",
                "obitos": 85,
                "populacao": 370868,
                "taxa_obitos_100mil": 22.9,
                "frota_total": 200000,
                "taxa_obitos_10mil_veiculos": 4.25,
            },
            {
                "cod_mun_ibge": "2927408",
                "municipio": "Salvador",
                "uf": "BA",
                "obitos": 155,
                "populacao": 2418005,
                "taxa_obitos_100mil": 6.4,
                "frota_total": 1100000,
                "taxa_obitos_10mil_veiculos": 1.41,
            },
        ]
    }
    detail = {
        "dimensao": "ocorrencia",
        "cod_mun_ibge": "2933307",
        "municipio": "Vitória da Conquista",
        "uf": "BA",
        "total_obitos": 85,
        "populacao": 370868,
        "taxa_obitos_100mil": 22.9,
        "frota_total": 200000,
        "taxa_obitos_10mil_veiculos": 4.25,
        "serie_mensal": [
            {"competencia": f"2024-{m:02d}", "obitos": 5 + (m % 4)} for m in range(1, 13)
        ],
    }
    serie_temporal = {
        "total_obitos": 240,
        "pontos": [
            {"competencia": f"2024-{m:02d}", "obitos": 15 + m, "dias_no_mes": 30}
            for m in range(1, 13)
        ],
    }
    dia_semana = {
        "total_obitos": 240,
        "distribuicao": [
            {"dia_semana": d, "obitos": 28 + d * 2, "dias_no_calendario": 52} for d in range(1, 8)
        ],
    }
    outliers = {
        "filtros": {"min_obitos": 5},
        "municipios": [
            {
                "municipio": "Gavião",
                "uf": "BA",
                "ano": 2024,
                "obitos_ano": 24,
                "share_dia_pico": 0.917,
                "share_mes_pico": 0.958,
            }
        ],
    }
    fluxo = {
        "direcao": "origens",
        "municipio_alvo": {"municipio": "Vitória da Conquista", "uf": "BA"},
        "total_obitos": 62,
        "proporcao_fora": 0.194,
        "arestas": [
            {
                "municipio": "Vitória da Conquista",
                "uf": "BA",
                "obitos": 50,
                "participacao": 0.806,
                "propria_municipio": True,
            },
            {
                "municipio": "Barra do Choça",
                "uf": "BA",
                "obitos": 12,
                "participacao": 0.194,
                "propria_municipio": False,
            },
        ],
    }
    catalog = {
        "catalog_version": "2026.08.05",
        "datasets": [
            {
                "id": "sim_silver_nacional_v2",
                "status": "validated",
                "quality": {"rows": 123456},
                "sha256": "abcdef1234567890",
            }
        ],
    }
    prelim_sum = {
        "total_obitos": 110,
        "obitos_por_mes": [{"competencia": f"2025-{m:02d}", "total": 10 + m} for m in range(1, 7)],
        "aviso_preliminar": {"completude_estimada": 0.72},
    }
    geo = _sample_geojson()

    _assert_valid_png(af.render_painel_sintese(summary, municipios_resp["municipios"], filters))
    _assert_valid_png(af.render_painel_serie_mensal(summary, filters))
    _assert_valid_png(af.render_painel_evolucao_anual(summary, filters))
    _assert_valid_png(af.render_painel_tipo_veiculo(summary, filters))
    _assert_valid_png(af.render_painel_faixa_etaria(summary, filters))
    _assert_valid_png(af.render_painel_sexo(summary, filters))
    _assert_valid_png(af.render_painel_ranking_municipios(municipios_resp, filters, "taxa_100mil"))
    _assert_valid_png(af.render_municipio_serie(detail, filters))
    _assert_valid_png(af.render_temporal_serie_mensal(serie_temporal, filters, "media_diaria"))
    _assert_valid_png(af.render_temporal_dia_semana(dia_semana, filters))
    _assert_valid_png(af.render_temporal_combinado(serie_temporal, dia_semana, filters))
    _assert_valid_png(af.render_temporal_sazonalidade(serie_temporal, filters))
    _assert_valid_png(af.render_temporal_outliers(outliers, filters))
    _assert_valid_png(af.render_mapa_coropletico(geo, filters, "relative", "classes_fixas"))
    _assert_valid_png(af.render_mapa_coropletico(geo, filters, "relative", "linear"))
    _assert_valid_png(af.render_fluxos_mapa(fluxo, geo, filters))
    _assert_valid_png(af.render_catalogo_metadados(catalog))
    _assert_valid_png(
        af.render_preliminares_comparacao(prelim_sum, summary, None, {**filters, "ano": 2025})
    )

    # Verifica formatos vetoriais (PDF e SVG)
    pdf_bytes = af.render_painel_serie_mensal(summary, filters, fmt="pdf")
    assert pdf_bytes.startswith(b"%PDF-")
    svg_bytes = af.render_mapa_coropletico(geo, filters, "relative", "classes_fixas", fmt="svg")
    assert b"<svg" in svg_bytes


def test_empty_slices_render_gracefully():
    empty_filters = {"dimensao": "ocorrencia", "ano": 2024}
    _assert_valid_png(
        af.render_painel_evolucao_anual(
            {"total_obitos": 10, "obitos_por_ano": [{"ano": 2024, "total": 10}]}, empty_filters
        )
    )
    _assert_valid_png(af.render_temporal_outliers({"municipios": []}, empty_filters))
    _assert_valid_png(
        af.render_mapa_coropletico({"type": "FeatureCollection", "features": []}, empty_filters)
    )


def test_export_router_tipos_and_catalogo_endpoint():
    client = TestClient(app)
    res_tipos = client.get("/api/sim/export/tipos")
    assert res_tipos.status_code == 200
    body = res_tipos.json()
    assert body["motor"] == "matplotlib"
    assert "EPSG:5880" in body["projecao_mapas"]
    assert body["dpi_padrao"] == 360
    assert len(body["figuras"]) == 17

    res_cat = client.get("/api/sim/export/figure?tipo=catalogo_metadados&formato=png")
    assert res_cat.status_code == 200
    assert res_cat.headers["content-type"] == "image/png"
    assert res_cat.headers["x-figure-engine"] == "matplotlib"
    assert res_cat.headers["x-figure-dpi"] == "360"
    assert "attachment; filename=" in res_cat.headers["content-disposition"]
    _assert_valid_png(res_cat.content, expected_dpi=360)

    # Validação de parâmetros obrigatórios
    assert client.get("/api/sim/export/figure?tipo=municipio_serie").status_code == 422
    assert client.get("/api/sim/export/figure?tipo=fluxos_mapa").status_code == 422
    assert client.get("/api/sim/export/figure?tipo=inexistente").status_code == 422


@pytest.mark.requires_data
def test_export_router_real_data_figures():
    client = TestClient(app)
    for query in [
        "tipo=painel_sintese&uf=BA&ano=2024&formato=png",
        "tipo=painel_sintese&uf=BA&ano=2024&municipio=2933307&formato=png",
        "tipo=mapa_coropletico&uf=BA&ano=2024&escala=relative&modo_cor=classes_fixas&formato=png",
        "tipo=mapa_coropletico&uf=BA&ano=2024&escala=relative&modo_cor=linear&formato=png",
        "tipo=municipio_serie&municipio=293330&ano=2024&formato=png",
        "tipo=temporal_combinado&uf=BA&formato=png",
        "tipo=temporal_sazonalidade&uf=BA&formato=png",
        "tipo=temporal_outliers&regiao=Nordeste&min_obitos=5&formato=png",
        "tipo=fluxos_mapa&municipio=291125&direcao=origens&ano=2024&formato=png",
        "tipo=fluxos_mapa&municipio=2933307&direcao=origens&ano=2024&formato=png",
    ]:
        res = client.get(f"/api/sim/export/figure?{query}")
        assert res.status_code == 200, f"Falha em {query}: {res.text}"
        _assert_valid_png(res.content, expected_dpi=360)

    # Regressão: busca de 7 dígitos em /api/sim/municipios deve encontrar o município.
    res_mun = client.get("/api/sim/municipios?dimensao=ocorrencia&uf=BA&ano=2024&search=2933307")
    assert res_mun.status_code == 200
    assert res_mun.json()["total"] == 1
    assert res_mun.json()["municipios"][0]["taxa_obitos_100mil"] is not None
