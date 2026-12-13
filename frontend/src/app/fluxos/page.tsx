"use client";

import { copiarLinkDoRecorte } from "@/lib/clipboard";

import dynamic from "next/dynamic";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { ChevronDown, GitBranch } from "lucide-react";
import KpiStat from "@/components/ui/KpiStat";
import BarraDeRecorte from "@/components/ui/BarraDeRecorte";
import BotaoExportarAcademico from "@/components/ui/BotaoExportarAcademico";
import {
  fetchSimAnos,
  fetchSimFluxos,
  fetchSimFluxosGeo,
  fetchSimMunicipios,
  fetchSimTipos,
} from "@/lib/api";
import type { FluxoGeoFeatureCollection } from "@/lib/api";
import { formatNumber, formatPercentual } from "@/lib/format";
import { useRecorte } from "@/lib/url/useRecorte";
import type { SimFluxo, SimMunicipio } from "@/lib/types";

const FluxoMapView = dynamic(() => import("@/components/map/FluxoMapView"), {
  ssr: false,
});

function pct(value: number): string {
  return `${formatPercentual(value * 100)}%`;
}

function MunicipioCombobox({
  value,
  onChange,
}: {
  value: SimMunicipio | null;
  onChange: (m: SimMunicipio | null) => void;
}) {
  const [search, setSearch] = useState(
    value ? `${value.municipio} - ${value.uf}` : "",
  );
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<SimMunicipio[]>([]);
  const [searching, setSearching] = useState(false);
  // Auditoria M9: selecionar so funcionava por clique/onMouseDown — ArrowDown
  // + Enter nao selecionava nada, barreira de acessibilidade real.
  const [destacado, setDestacado] = useState(-1);
  const ref = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const selecionar = (m: SimMunicipio) => {
    onChange(m);
    setSearch(`${m.municipio} - ${m.uf}`);
    setOpen(false);
    setResults([]);
    setDestacado(-1);
  };

  useEffect(() => {
    if (value) setSearch(`${value.municipio} - ${value.uf}`);
  }, [value]);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node))
        setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const doSearch = useCallback((term: string) => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (term.length < 2) {
      setResults([]);
      return;
    }
    setSearching(true);
    debounceRef.current = setTimeout(() => {
      fetchSimMunicipios({ dimensao: "ocorrencia", municipio: term }, 1, 10)
        .then((r) => setResults(r.municipios))
        .catch(() => setResults([]))
        .finally(() => setSearching(false));
    }, 300);
  }, []);

  return (
    <div ref={ref} className="relative w-full max-w-xs">
      <label
        htmlFor="municipio-alvo"
        className="mb-1 block text-[11px] font-medium uppercase tracking-wider"
        style={{ color: "var(--ink-2)" }}
      >
        Municipio alvo
      </label>
      <div className="relative">
        <input
          id="municipio-alvo"
          type="text"
          value={search}
          placeholder="Digite o nome ou codigo IBGE..."
          className="h-9 w-full rounded-lg px-2.5 pr-8 text-sm focus:outline-none focus:ring-2"
          style={{
            backgroundColor: "var(--surface)",
            border: "1px solid var(--border)",
            color: "var(--ink)",
            ["--tw-ring-color" as string]: "var(--brand)",
          }}
          onFocus={() => {
            setOpen(true);
            doSearch(search);
          }}
          onChange={(e) => {
            const term = e.target.value;
            setSearch(term);
            setOpen(true);
            setDestacado(-1);
            if (!term) {
              onChange(null);
              setResults([]);
              return;
            }
            doSearch(term);
          }}
          onKeyDown={(e) => {
            if (!open || results.length === 0) return;
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setDestacado((i) => (i + 1) % results.length);
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setDestacado((i) => (i <= 0 ? results.length - 1 : i - 1));
            } else if (e.key === "Enter") {
              e.preventDefault();
              if (destacado >= 0 && destacado < results.length)
                selecionar(results[destacado]);
            } else if (e.key === "Escape") {
              setOpen(false);
            }
          }}
          role="combobox"
          aria-expanded={open}
          aria-controls="fluxos-municipio-listbox"
          aria-activedescendant={
            destacado >= 0 ? `fluxos-municipio-opt-${destacado}` : undefined
          }
        />
        <ChevronDown
          className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4"
          style={{ color: "var(--ink-2)" }}
        />
      </div>
      {open && (results.length > 0 || searching) && (
        <ul
          id="fluxos-municipio-listbox"
          role="listbox"
          className="absolute z-50 mt-1 w-full max-h-64 overflow-y-auto rounded-lg py-1 shadow-lg"
          style={{
            backgroundColor: "var(--surface)",
            border: "1px solid var(--border)",
          }}
        >
          {searching && results.length === 0 && (
            <li className="px-3 py-2 text-sm" style={{ color: "var(--ink-2)" }}>
              Buscando...
            </li>
          )}
          {results.map((m, i) => (
            <li
              key={m.cod_mun_ibge}
              id={`fluxos-municipio-opt-${i}`}
              role="option"
              aria-selected={i === destacado}
              className="cursor-pointer px-3 py-2 text-sm transition-colors"
              style={{
                color: "var(--ink)",
                backgroundColor:
                  i === destacado ? "var(--brand-soft)" : "transparent",
              }}
              onMouseEnter={() => setDestacado(i)}
              onMouseDown={(e) => {
                e.preventDefault();
                selecionar(m);
              }}
            >
              <span className="font-medium">{m.municipio}</span>
              <span
                className="ml-2 text-[11px]"
                style={{ color: "var(--ink-2)" }}
              >
                {m.uf} · {m.cod_mun_ibge}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// Auditoria M5: /fluxos era uma das duas telas (com /temporal) sem URL sync
// nem BarraDeRecorte — cada interacao (municipio, ano, veiculo) ficava so
// no estado local, sem link do recorte reproduzivel. useSearchParams()
// exige boundary de Suspense na pre-renderizacao estatica (ver dashboard).
export default function FluxosPage() {
  return (
    <Suspense
      fallback={
        <div
          className="flex h-96 items-center justify-center text-sm"
          style={{ color: "var(--ink-2)" }}
        >
          Carregando...
        </div>
      }
    >
      <FluxosContent />
    </Suspense>
  );
}

function FluxosContent() {
  const { recorte, patchRecorte, registrarAnosDisponiveis } = useRecorte();
  const ano = recorte.ano;
  const tipoVeiculo = recorte.tipo_veiculo;

  const [direcao, setDirecao] = useState<"origens" | "destinos">("origens");
  const [municipioSelecionado, setMunicipioSelecionado] =
    useState<SimMunicipio | null>(null);

  const [anos, setAnos] = useState<number[]>([]);
  const [tipos, setTipos] = useState<string[]>([]);

  const [fluxo, setFluxo] = useState<SimFluxo | null>(null);
  const [geoData, setGeoData] = useState<FluxoGeoFeatureCollection | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // So auto-seleciona o ultimo ano na carga inicial, e so se a URL nao ja
  // tiver definido um (mesmo guard usado em dashboard/mapa pro filtro Ano).
  useEffect(() => {
    fetchSimAnos("ocorrencia").then((r) => {
      setAnos(r.anos);
      registrarAnosDisponiveis(r.anos);
      if (recorte.ano == null && r.anos.length)
        patchRecorte({ ano: r.anos.at(-1) });
    });
    fetchSimTipos("ocorrencia").then((r) => setTipos(r.tipos));
  }, [patchRecorte, recorte.ano, registrarAnosDisponiveis]);

  useEffect(() => {
    const codigo = recorte.municipio;
    if (!codigo) return;
    fetchSimMunicipios(
      { dimensao: "ocorrencia", municipio: codigo },
      1,
      10,
    ).then((r) => {
      const encontrado = r.municipios.find(
        (m) => m.cod_mun_ibge.slice(0, 6) === codigo.slice(0, 6),
      );
      if (encontrado) setMunicipioSelecionado(encontrado);
    });
  }, [recorte.municipio]);



  useEffect(() => {
    if (!municipioSelecionado) return;
    const code = municipioSelecionado.cod_mun_ibge.slice(0, 6);
    setLoading(true);
    setError(null);

    Promise.all([
      fetchSimFluxos(code, direcao, { ano, tipo_veiculo: tipoVeiculo }),
      fetchSimFluxosGeo(code, direcao, { ano, tipo_veiculo: tipoVeiculo }),
    ])
      .then(([f, g]) => {
        setFluxo(f);
        setGeoData(g);
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Erro ao carregar fluxos",
        ),
      )
      .finally(() => setLoading(false));
  }, [municipioSelecionado, direcao, ano, tipoVeiculo]);

  const codigoAlvo = municipioSelecionado?.cod_mun_ibge?.slice(0, 6) ?? "";

  return (
    <div className="space-y-4">
      {/* Header */}
      <div>
        <h1 className="text-lg font-bold" style={{ color: "var(--ink)" }}>
          Fluxos Residencia-Ocorrencia
        </h1>
        <p className="text-xs" style={{ color: "var(--ink-2)" }}>
          Visualize a ligacao entre municipio de ocorrencia e municipio de
          residencia das vitimas
        </p>
      </div>

      {/* Controls */}
      <div
        className="flex flex-wrap items-end gap-4 rounded-xl p-4"
        style={{
          backgroundColor: "var(--surface)",
          border: "1px solid var(--border)",
        }}
      >
        <MunicipioCombobox
          value={municipioSelecionado}
          onChange={(m) => {
            setMunicipioSelecionado(m);
            patchRecorte({ municipio: m?.cod_mun_ibge });
          }}
        />

        {/* Direcao */}
        <div className="flex flex-col gap-1">
          <span
            className="text-[11px] font-medium uppercase tracking-wider"
            style={{ color: "var(--ink-2)" }}
          >
            Direcao
          </span>
          <div
            className="flex overflow-hidden rounded-lg"
            style={{ border: "1px solid var(--border)" }}
          >
            <button
              type="button"
              onClick={() => setDirecao("origens")}
              className="px-3 py-2 text-xs font-medium transition-colors"
              style={{
                backgroundColor:
                  direcao === "origens" ? "var(--brand)" : "var(--surface)",
                color: direcao === "origens" ? "var(--canvas)" : "var(--ink-2)",
              }}
            >
              Origens das vitimas
            </button>
            <button
              type="button"
              onClick={() => setDirecao("destinos")}
              className="px-3 py-2 text-xs font-medium transition-colors"
              style={{
                backgroundColor:
                  direcao === "destinos" ? "var(--brand)" : "var(--surface)",
                color:
                  direcao === "destinos" ? "var(--canvas)" : "var(--ink-2)",
              }}
            >
              Destinos dos residentes
            </button>
          </div>
        </div>

        {/* Ano */}
        <div className="flex flex-col gap-1">
          <label
            htmlFor="fluxos-ano"
            className="text-[11px] font-medium uppercase tracking-wider"
            style={{ color: "var(--ink-2)" }}
          >
            Ano
          </label>
          <select
            id="fluxos-ano"
            value={ano ?? ""}
            onChange={(e) =>
              patchRecorte({
                ano: e.target.value ? Number(e.target.value) : undefined,
              })
            }
            className="h-9 min-w-[110px] rounded-lg px-2.5 text-sm focus:outline-none focus:ring-2"
            style={{
              backgroundColor: "var(--surface)",
              border: "1px solid var(--border)",
              color: "var(--ink)",
            }}
          >
            <option value="">Todos</option>
            {anos.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </div>

        {/* Veiculo */}
        <div className="flex flex-col gap-1">
          <label
            htmlFor="fluxos-veiculo"
            className="text-[11px] font-medium uppercase tracking-wider"
            style={{ color: "var(--ink-2)" }}
          >
            Veiculo
          </label>
          <select
            id="fluxos-veiculo"
            value={tipoVeiculo ?? ""}
            onChange={(e) =>
              patchRecorte({ tipo_veiculo: e.target.value || undefined })
            }
            className="h-9 min-w-[140px] rounded-lg px-2.5 text-sm focus:outline-none focus:ring-2"
            style={{
              backgroundColor: "var(--surface)",
              border: "1px solid var(--border)",
              color: "var(--ink)",
            }}
          >
            <option value="">Todos</option>
            {tipos.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
      </div>

      <BarraDeRecorte
        chips={[
          ...(municipioSelecionado
            ? [
                {
                  rotulo: "Município alvo",
                  valor: `${municipioSelecionado.municipio} - ${municipioSelecionado.uf}`,
                },
              ]
            : []),
          {
            rotulo: "Direção",
            valor:
              direcao === "origens"
                ? "Origens das vitimas"
                : "Destinos dos residentes",
          },
          { rotulo: "Ano", valor: ano ? String(ano) : "Todos" },
          ...(tipoVeiculo ? [{ rotulo: "Veículo", valor: tipoVeiculo }] : []),
        ]}
        n={fluxo?.total_obitos ?? 0}
        aoClicarLink={copiarLinkDoRecorte}
      />

      {/* Direcao description */}
      {municipioSelecionado && (
        <div
          className="rounded-lg px-4 py-2 text-xs"
          style={{
            backgroundColor: "var(--brand-soft)",
            color: "var(--brand)",
            border: "1px solid var(--brand)",
          }}
        >
          {direcao === "origens" ? (
            <>
              <b>Origens das vitimas:</b> municipio de ocorrencia fixado em{" "}
              <b>{municipioSelecionado.municipio}</b>. As linhas indicam os
              municipios de residencia das vitimas.
            </>
          ) : (
            <>
              <b>Destinos dos residentes:</b> municipio de residencia fixado em{" "}
              <b>{municipioSelecionado.municipio}</b>. As linhas indicam onde
              ocorreram os obitos dos seus residentes.
            </>
          )}
        </div>
      )}

      {/* Loading / Error */}
      {loading && (
        <div
          className="flex h-16 items-center justify-center text-sm"
          style={{ color: "var(--ink-2)" }}
        >
          Carregando fluxos...
        </div>
      )}
      {error && !loading && (
        <div
          className="rounded-lg px-4 py-3 text-sm"
          style={{
            backgroundColor: "var(--risk-1)",
            color: "var(--risk-5)",
            border: "1px solid var(--risk-5)",
          }}
        >
          {error}
        </div>
      )}

      {/* KPIs */}
      {fluxo && !loading && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiStat
            rotulo="Total de obitos"
            valor={formatNumber(fluxo.total_obitos)}
            denominador={`${fluxo.municipio_alvo.municipio} · ${ano ?? "todos os anos"}`}
          />
          <KpiStat
            rotulo="Proprio municipio"
            valor={formatNumber(fluxo.obitos_proprio_municipio)}
            denominador={`${pct(fluxo.total_ambos_encontrados > 0 ? fluxo.obitos_proprio_municipio / fluxo.total_ambos_encontrados : 0)} do total com geo. encontrada`}
          />
          <KpiStat
            rotulo="Outros municipios"
            valor={formatNumber(fluxo.obitos_fora)}
            denominador={`${pct(fluxo.proporcao_fora)} dos obitos com geo. encontrada`}
          />
          <KpiStat
            rotulo="Municipios conectados"
            valor={formatNumber(fluxo.municipios_conectados)}
            denominador="Com pelo menos 1 obito encontrado"
          />
        </div>
      )}

      {/* Map */}
      {fluxo && geoData && !loading && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-end gap-2">
            <BotaoExportarAcademico
              params={{
                tipo: "fluxos_mapa",
                municipio: codigoAlvo,
                direcao,
                ano,
                tipo_veiculo: tipoVeiculo || undefined,
              }}
              rotulo="Mapa de fluxos PNG (360 DPI)"
              incluirPdf
              incluirSvg
            />
          </div>
          <div
            className="h-[520px] overflow-hidden rounded-xl"
            style={{
              backgroundColor: "var(--surface)",
              border: "1px solid var(--border)",
            }}
          >
            <FluxoMapView
              geoData={geoData}
              arestas={fluxo.arestas}
              codigoAlvo={codigoAlvo}
              direcao={direcao}
            />
          </div>
        </div>
      )}

      {/* Table */}
      {fluxo && !loading && (
        <div
          className="rounded-xl overflow-hidden"
          style={{ border: "1px solid var(--border)" }}
        >
          <div
            className="px-4 py-3"
            style={{
              borderBottom: "1px solid var(--border)",
              backgroundColor: "var(--surface)",
            }}
          >
            <h2
              className="text-sm font-semibold"
              style={{ color: "var(--ink)" }}
            >
              {direcao === "origens"
                ? "Municipios de residencia das vitimas"
                : "Municipios de ocorrencia dos residentes"}
            </h2>
            <p className="text-xs" style={{ color: "var(--ink-2)" }}>
              Top {fluxo.filtros.top_n} por obitos ·{" "}
              {fluxo.total_ambos_encontrados} obitos com ambas as geografias
              encontradas
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr
                  style={{
                    borderBottom: "1px solid var(--border)",
                    backgroundColor: "var(--surface)",
                  }}
                >
                  {[
                    "#",
                    "Municipio",
                    "UF",
                    "Obitos",
                    "Participacao",
                    "Status geo.",
                  ].map((h) => (
                    <th
                      key={h}
                      className="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider"
                      style={{ color: "var(--ink-2)" }}
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {fluxo.arestas.map((edge, i) => (
                  <tr
                    key={edge.cod_mun_ibge}
                    style={{
                      borderBottom: "1px solid var(--border)",
                      backgroundColor: edge.propria_municipio
                        ? "var(--brand-soft)"
                        : "transparent",
                    }}
                  >
                    <td
                      className="px-4 py-2.5 text-[11px] tabular-nums"
                      style={{ color: "var(--ink-2)" }}
                    >
                      {i + 1}
                    </td>
                    <td
                      className="px-4 py-2.5 font-medium"
                      style={{ color: "var(--ink)" }}
                    >
                      {edge.municipio}
                      {edge.propria_municipio && (
                        <span
                          className="ml-2 rounded-full px-1.5 py-0.5 text-[10px] font-semibold"
                          style={{
                            backgroundColor: "var(--brand)",
                            color: "var(--canvas)",
                          }}
                        >
                          Proprio
                        </span>
                      )}
                    </td>
                    <td
                      className="px-4 py-2.5"
                      style={{ color: "var(--ink-2)" }}
                    >
                      {edge.uf}
                    </td>
                    <td
                      className="px-4 py-2.5 tabular-nums font-medium"
                      style={{ color: "var(--ink)" }}
                    >
                      {formatNumber(edge.obitos)}
                    </td>
                    <td
                      className="px-4 py-2.5 tabular-nums"
                      style={{ color: "var(--ink-2)" }}
                    >
                      {pct(edge.participacao)}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className="rounded-full px-2 py-0.5 text-[11px] font-medium"
                        style={{
                          backgroundColor:
                            edge.geografia_status === "encontrado"
                              ? "var(--ok-soft)"
                              : "var(--risk-1)",
                          color:
                            edge.geografia_status === "encontrado"
                              ? "var(--ok)"
                              : "var(--risk-5)",
                        }}
                      >
                        {edge.geografia_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div
            className="px-4 py-2 text-[10px]"
            style={{
              backgroundColor: "var(--surface)",
              borderTop: "1px solid var(--border)",
              color: "var(--ink-2)",
            }}
          >
            {fluxo.notas_metodologicas}
          </div>
        </div>
      )}

      {/* Empty state */}
      {!municipioSelecionado && !loading && (
        <div
          className="flex h-48 flex-col items-center justify-center gap-2 rounded-xl"
          style={{
            backgroundColor: "var(--surface)",
            border: "1px solid var(--border)",
          }}
        >
          <GitBranch className="h-8 w-8" style={{ color: "var(--ink-2)" }} />
          <p className="text-sm font-medium" style={{ color: "var(--ink-2)" }}>
            Selecione um municipio para visualizar os fluxos
          </p>
          <p className="text-xs" style={{ color: "var(--ink-2)" }}>
            Digite o nome ou codigo IBGE no campo acima
          </p>
        </div>
      )}
    </div>
  );
}
