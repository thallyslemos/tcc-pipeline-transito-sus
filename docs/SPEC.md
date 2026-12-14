# SPEC — Pipeline Analítico de Acidentes de Trânsito no SUS

> **Documento raiz de especificações (Spec-Driven Development)**
> Versão: 1.0 — Atualizado em: 2026-05-12

---

## 1. Visão do Projeto

Sistema de apoio à decisão que analisa o impacto econômico e as macrotendências de acidentes de trânsito nos dados públicos do Sistema Único de Saúde (SUS) do Brasil.

### Objetivos

1. **Ingerir** microdados de mortalidade (SIM) e custos ambulatoriais (SIA) do DATASUS via PySUS
2. **Transformar** em arquitetura Medallion (Bronze -> Silver -> Gold) com DuckDB + Parquet
3. **Enriquecer** com dados demográficos do IBGE (localidades, coordenadas, população)
4. **Expor** via API REST (FastAPI) para dashboards, mapas e indicadores relativos
5. **Predizer** tendências de 12 meses com o modelo TimesFM (Google Research)
6. **Consultar** via chat com Ollama + MCP tools (linguagem natural -> SQL)

### Fontes de Dados

| Base | Sistema | Órgão | Status | Indicadores |
|------|---------|-------|--------|-------------|
| **SIM** | Sistema de Informações sobre Mortalidade | DATASUS/SVS | ✅ Implementada | Taxa mortalidade 100k, distribuição por faixa/tipo |
| **SIA/PA** | Sistema de Informações Ambulatoriais | DATASUS | ⚠️ Opcional | Custo per capita (temporariamente desabilitado para otimização) |
| **IBGE** | Tabela 6579 SIDRA + API Localidades | IBGE | ⚠️ Parcial | População, coordenadas, malhas |
| **SENATRAN** | Frota de veículos por município | SENATRAN | ✅ Validado (2010–2024) | Óbitos por 10k veículos com `frota_municipio_ano.parquet` |
| **PRF** | Acidentes nas estradas | PRF | ⏳ Pendente | Cruzamento com SIM |
| **RENAEST** | Rondas integradas | PRF/Estado | ⏳ Pendente | Validação de ocorrências |

---

## 2. Arquitetura Atual

```mermaid
flowchart TB
    subgraph Fontes[Fontes]
        SIM[SIM - Óbitos]
        SIA[SIA - Ambulatorial]
        IBGE[IBGE - Demografia]
    end

    subgraph PipelineETL[Pipeline ETL]
        PySUS[PySUS Fetcher]
        DuckDB[(DuckDB Engine)]
        Parquet[(Parquet Medallion)]
    end

    subgraph Consumo[Consumo]
        FastAPI[FastAPI REST]
        MCP[MCP Server]
        Next[Next.js Dashboard]
    end

    SIM -->|FTP| PySUS
    SIA -->|FTP| PySUS
    IBGE -->|HTTP| PySUS
    PySUS --> Parquet
    Parquet --> DuckDB
    DuckDB --> FastAPI
    DuckDB --> MCP
    MCP -->|Ollama| LLM[LLM Local]
    FastAPI --> Next
```

### Stack Tecnológica Atual

| Camada | Tecnologia |
|--------|------------|
| ETL Engine | DuckDB 1.0+ (OLAP in-process) |
| Armazenamento | Apache Parquet (colunar) |
| Backend | FastAPI + Pydantic |
| Frontend | Next.js 16 + Tailwind + Recharts + MapLibre GL JS |
| IA Preditiva | TimesFM (Google Research) |
| IA Conversacional | FastMCP + Ollama |
| Testes | pytest (suite principal; ~64 testes passando localmente) |
| Lint/Format | ruff |

---

## 3. Indicadores Implementados

### 3.1 Taxa de Mortalidade por 100 mil habitantes

```python
taxa_mortalidade = (total_obitos / populacao_estimada) * 100.000
```

- **Fonte numerador**: SIM (CODMUNOCOR ou CODMUNRES)
- **Fonte denominador**: IBGE Tabela 6579 (estimativas anuais)
- **Referência**: DATASUS Ficha C.12

### 3.2 Custo per Capita

```python
custo_per_capita = custo_total_SUS / populacao_estimada
```

- **Fonte numerador**: SIA/PA (`PA_VALAPR` filtrado CID V01-V89)
- **CUIDADO**: `PA_VALAPR` já é o total — não multiplicar por `PA_QTDAPR`
- **Status**: Temporariamente desabilitado para priorizar SIM

### 3.3 Óbitos por 10 mil veículos

```python
taxa_veiculos = (total_obitos / frota_municipio) * 10.000
```

- **Fonte frota**: ETL auditado `senatran_pipeline.py` → Gold `frota_municipio_ano.parquet` (`--senatran` no `run.py`; legado `--frota` mantido).
- **API SIM**: campos `frota_total`, `frota_status` e `taxa_obitos_10mil_veiculos` em `GET /api/sim/municipio/{cod}`, `GET /api/sim/municipios`, `GET /api/sim/geo` e `GET /api/sim/summary` (`denominadores.frota` dinâmico quando `ano` informado).
- **API SENATRAN**: `GET /api/senatran/metadata`, `/municipios`, `/municipio/{cod}` sobre a Gold validada.
- **Granularidade diária**: apenas dimensão **ocorrência** (`GET /api/dashboard/municipio/{cod}/serie-diaria?ano=&dimensao=ocorrencia`).

---

## 3.4 Contrato SIM do mapa

`GET /api/sim/geo` retorna um `FeatureCollection` filtrado pelo SIM e enriquecido com a malha municipal IBGE.

Cada propriedade municipal inclui `cod_mun_ibge`, `municipio`, `uf`, `valor`, `has_data`, `populacao`, `taxa_obitos_100mil`, `frota_total`, `frota_status` e `taxa_obitos_10mil_veiculos`.

- `has_data=false` significa que o municipio pertence ao recorte geografico, mas nao possui obito no filtro atual; o poligono deve continuar visivel em cor neutra.
- `frota_status=indisponivel` exige `taxa_obitos_10mil_veiculos=null`; nao usar zero nem outro denominador como fallback.
- a taxa veicular so pode ser exibida quando a frota SENATRAN do mesmo municipio e ano estiver materializada e validada.

## 4. Status de Implementação por Camada

### 4.1 Pipeline ETL (data-pipeline/)

| Script | Status | Descrição |
|--------|--------|-----------|
| `run.py` | ✅ Implementado | Orquestrador CLI (`--gold`, `--frota`, `--senatran`, `--sim-evidence`, etc.) |
| `bronze.py` | ✅ Implementado | Ingere .dbc via PySUS -> Parquet |
| `silver.py` | ✅ Implementado | Filtra CID V01-V89, deriva tipo_veiculo/faixa_etaria |
| `gold.py` | ✅ Implementado | Agrega por municipio/mes (ocorrencia + residencia) |
| `gold_timeseries.py` | ✅ Implementado | Serie diaria `eventos_diarios_municipio.parquet` |
| `frota_gold.py` | ⚠️ Legado | CSV normalizado → `frota_municipio_ano.parquet` |
| `senatran_pipeline.py` | ✅ Implementado | Bronze→Silver→Gold frota municipal auditada (2010–2024) |
| `ibge_fetcher.py` | ⚠️ Parcial | Baixa coordenadas/população, mas faz muitas chamadas HTTP |
| `ibge.py` | ✅ Implementado | Funções auxiliares (get_info, get_populacao) |

### 4.2 Backend API (backend/)

| Endpoint | Status | Filtros |
|---------|--------|--------|
| `GET /api/dashboard/summary` | ✅ | ano, municipio, uf, regiao, tipo_veiculo, dimensao |
| `GET /api/dashboard/municipios` | ✅ | uf, regiao, dimensao |
| `GET /api/dashboard/municipio/{cod}` | ✅ | ano, dimensao |
| `GET /api/dashboard/municipio/{cod}/serie-diaria` | ✅ | `ano` (query), `dimensao` (só ocorrência tem série diária) |
| `GET /api/dashboard/mapa` | ✅ | ano, uf, regiao, dimensao, metrica |
| `GET /api/sim/geo` | SIM-only; ano, UF, regiao, dimensao e tipo_veiculo; retorna todos os poligonos IBGE do recorte e campos opcionais de frota |
| `GET /api/sim/municipios` | SIM-only; paginacao; inclui `frota_total`, `frota_status`, `taxa_obitos_10mil_veiculos` quando `ano` informado |
| `GET /api/sim/municipio/{cod}` | SIM-only; serie mensal + frota SENATRAN pareada por ano |
| `GET /api/senatran/*` | Consulta publica da Gold frota validada |
| `GET /api/geo/municipios` | Legado; nao usado pelo mapa SIM ativo |
| `GET /api/indicadores/municipio/{cod}` | ✅ | ano, dimensao; anos com dados via `DISTINCT ano` na view SIM |
| `GET /api/indicadores/ranking` | ✅ | ano, metrica, uf, regiao |

Resposta resumida `GET /api/dashboard/municipio/{cod}/serie-diaria`: `serie_diaria_disponivel`, `pontos` (`data`, `obitos`), `resumo` com `total_obitos_ano`, `dia_pico`, `share_obitos_no_dia_pico`, `alerta_concentracao`, limiares; ou `motivo` quando indisponível (residência ou Parquet ausente).

### 3.5 Contrato temporal — série mensal

`GET /api/sim/temporal/serie-mensal` retorna a distribuição mensal de óbitos no recorte filtrado.

**Query:** `dimensao` (ocorrencia|residencia), `ano`, opcionalmente `uf`, `regiao`, `cod_mun_ibge`, `tipo_veiculo`.

**Resposta:**

```json
{
  "pontos": [
    {
      "competencia": "2024-02",
      "obitos": 209,
      "dias_no_mes": 29,
      "media_diaria": 7.21
    }
  ],
  "resumo": {
    "total_obitos": 3105,
    "media_mensal": 258.75,
    "media_diaria_geral": 8.48,
    "mes_pico": "2024-01",
    "mes_pico_media_diaria": 9.12,
    "meses_com_obito": 12,
    "classe_concentracao": "difuso"
  }
}
```

- `dias_no_mes`: dias civis do mês (`calendar.monthrange`).
- `media_diaria`: `obitos / dias_no_mes`, arredondado a 2 casas.
- `media_diaria_geral`: `total_obitos / soma(dias_no_mes)` no período filtrado.
- `mes_pico_media_diaria`: média diária do mês com maior contagem absoluta de óbitos.

### 3.6 Contrato de exportação acadêmica em Matplotlib

Endpoints dedicados para geração server-side de figuras prontas para publicação acadêmica (TCC, artigos SBC/ABNT) sem captura de elementos de navegação da interface:

- `GET /api/sim/export/tipos` — retorna metadados do motor (`matplotlib`), projeção oficial (`EPSG:5880`), formatos suportados (`png`, `pdf`, `svg`), `dpi_padrao` (`360`) e catálogo das 17 figuras disponíveis.
- `GET /api/sim/export/figure` — gera e devolve a figura no formato solicitado (`image/png`, `application/pdf` ou `image/svg+xml`) com `Content-Disposition: attachment` e cabeçalhos `X-Figure-Engine: matplotlib` e `X-Figure-DPI`.

**Parâmetros principais:** `tipo` (obrigatório), `formato` (`png|pdf|svg`, padrão `png`), `dpi` (`150..600`, padrão `360`), `dimensao` (`ocorrencia|residencia`), `ano`, `ano_inicio`, `ano_fim`, `uf`, `regiao`, `tipo_veiculo`, `municipio`, `direcao` (`origens|destinos`), `top_n`, `min_obitos`, `escala` (`relative|total|vehicle_rate`), `modo_cor` (`classes_fixas|linear`), `modo_temporal` (`obitos|media_diaria`), `ordenar_por` (`obitos|taxa_100mil|taxa_veicular`).

**Garantias metodológicas e cartográficas:**
- Consome exatamente as mesmas funções/consultas dos endpoints `/api/sim/*` (fonte única de verdade).
- Mapas coropléticos e de fluxos usam projeção analítica **SIRGAS 2000 / Brazil Polyconic (`EPSG:5880`)** sobre o elipsoide GRS 1980, com seta de Norte geográfico real, barra de escala métrica em km e hachura (`////`) para municípios sem registro no recorte.
- Saídas vetoriais usam fontes Type 42 (`pdf.fonttype = 42`) e texto editável em SVG (`svg.fonttype = 'none'`).

### 4.3 Frontend (frontend/src/app/)

| Página | Status | Filtros |
|--------|--------|--------|
| `/dashboard` | ✅ | dimensao, regiao, uf, ano, municipio, tipo_veiculo |
| `/municipio` | ✅ | dimensao, regiao, uf, ano, municipio; gráficos anual/mensal/diário, export CSV anual, alerta de concentração |
| `/mapa` | SIM-only; dimensao, regiao, UF, ano e tipo_veiculo; poligonos sem registro permanecem neutros |
| `/ranking` | ✅ | dimensao, uf, ano; ordenacao por taxa /100 mil, /10 mil veic. ou obitos |
| `/previsao` | 🔄 Em desenvolvimento | — |
| `/chat` | 🔄 Em desenvolvimento | — |

---

## 5. Matriz de Capacidades: Existe vs Planejado

| Capacidade | Status | Notas |
|------------|--------|-------|
| Filtro por ano | ✅ | Implementado em todos endpoints |
| Filtro por UF | ✅ | Implementado |
| Filtro por Região | ✅ | Implementado |
| Filtro por Município | ✅ | Implementado |
| Filtro por Tipo Veículo | ✅ | Implementado |
| Filtro por Dimensão (ocorr/resid) | ✅ | Implementado |
| Filtro por Faixa Etária | ⏳ | Existe no schema Silver, não exposto no frontend |
| Filtro por Sexo | ⏳ | Existe no schema Silver, não exposto no frontend |
| Indicador: Mortalidade/100k | ✅ | Implementado |
| Indicador: Custo per capita | ⚠️ | SIA desabilitado temporariamente |
| Indicador: Óbitos/10k veículos | ✅ | Gold SENATRAN + join no mart SIM v2; UI degrada sem ano ou frota |
| Série diária + alerta de pico (share no dia máximo) | ✅ | `serie-diaria` + página município |
| Mapa com polígonos IBGE | ✅ | GeoJSON com PostGIS future |
| Ranking de municípios | ✅ | Página `/ranking` |
| Previsão TimesFM | 🔄 | Endpoint existe, UI em desenvolvimento |

---

## 6. Dicionário de Dados

Ver [`MODELAGEM_DADOS.md`](MODELAGEM_DADOS.md) para schema completo com status de implementação.

---

## 7. Regras de Negócio

Ver [`FINANCEIRO.md`](FINANCEIRO.md) para metodologia de cálculos financeiros.

Ver [`DADOS_MUNICIPIO.md`](DADOS_MUNICIPIO.md) para semântica de município (ocorrência vs residência).

---

## 8. Problemas Conhecidos (Gap Analysis)

| # | Problema | Impacto | Solução Proposta |
|---|----------|--------|------------------|
| G1 | `lat/lon` null no Gold | Mapa não mostra coordenadas | Executar `ibge_fetcher.py` separadamente |
| G2 | GeoJSON usa código 6d vs 7d | Polígonos mismatched | Fuzzy matching NFKD (99.95% cobertura com SENATRAN) |
| G3 | SIA muito lento (milhões registros) | Bloqueia desenvolvimento | Tornar SIA opcional (`--no-sia`) |
| G4 | IBGE fetcher faz centenas de chamadas HTTP | Pipeline demora 10+ min só em IBGE | Fetch uma vez, cache persistente |
| G5 | SIDRA/API pode variar formato | Break parsing | Verificar após atualização IBGE |

---

## 9. Próximos Passos (Roadmap)

| Fase | Ação | Prioridade |
|------|------|------------|
| 1 | Otimizar ETL: SIA opcional + IBGE cache | 🔴 Alta |
| 2 | Fetcher oficial SENATRAN + harmonização 7d IBGE na frota | 🟡 Média |
| 3 | Migrar para Postgres + PostGIS | 🟡 Média |
| 4 | Integrar PRF (cruzamento validate) | 🟢 Baixa |
| 5 | UI de previsão TimesFM | 🟢 Baixa |

---

## 10. Referências Cruzadas

| Documento | Descrição |
|----------|-----------|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Arquitetura técnica e diagramas |
| [`MODELAGEM_DADOS.md`](MODELAGEM_DADOS.md) | Schema completo + gap analysis |
| [`BACKLOG_TAREFAS.md`](BACKLOG_TAREFAS.md) | Iterações e status de tarefas |
| [`PIPELINE_ETL.md`](PIPELINE_ETL.md) | Proposta de otimização do ETL |
| [`adr/ADR-001_ENGINE_CHOICE.md`](adr/ADR-001_ENGINE_CHOICE.md) | Decisão arquitetural: DuckDB vs Postgres |
| [`FINANCEIRO.md`](FINANCEIRO.md) | Metodologia de cálculos financeiros |
| [`DADOS_MUNICIPIO.md`](DADOS_MUNICIPIO.md) | Semântica de município |

---

*Última atualização: 2026-05-12*