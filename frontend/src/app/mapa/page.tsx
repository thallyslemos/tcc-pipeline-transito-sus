"use client";

import { copiarLinkDoRecorte } from "@/lib/clipboard";

import dynamic from "next/dynamic";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import FilterBar from "@/components/filters/FilterBar";
import BarraDeRecorte from "@/components/ui/BarraDeRecorte";
import BotaoExportarAcademico from "@/components/ui/BotaoExportarAcademico";
import { fetchMapa, fetchSimAnos, fetchSimMunicipios, fetchSimTipos } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { useRecorte } from "@/lib/url/useRecorte";
import { buildFiltrosAgregados, valoresRecorteFilter } from "@/lib/filtros/buildFilterDefs";
import type { FilterValues, MapPoint, SimMunicipio } from "@/lib/types";
import type { MapScaleMode } from "@/components/map/MapLegend";

const MapView = dynamic(() => import("@/components/map/MapView"), { ssr: false });

// useSearchParams() exige boundary de Suspense na pre-renderizacao estatica
// do App Router (ver dashboard/page.tsx).
export default function MapaPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-96 items-center justify-center text-sm" style={{ color: "var(--ink-2)" }}>
          Carregando...
        </div>
      }
    >
      <MapaContent />
    </Suspense>
  );
}

const CLASSE_ESCALA = "rounded-lg px-3 py-1.5 bg-[var(--surface)] transition-colors enabled:hover:bg-[var(--sunken)] aria-pressed:bg-[var(--brand-soft)] enabled:aria-pressed:hover:bg-[var(--brand-soft)] focus-visible:ring-2 focus-visible:ring-[var(--brand)] disabled:cursor-not-allowed disabled:opacity-50";

function MapaContent() {
  const { recorte: filters, setRecorte, patchRecorte, registrarAnosDisponiveis } = useRecorte();
  const [anos, setAnos] = useState<number[]>([]);
  const [ufs, setUfs] = useState<string[]>([]);
  const [data, setData] = useState<MapPoint[]>([]);
  const [municipios, setMunicipios] = useState<SimMunicipio[]>([]);
  const [tipos, setTipos] = useState<string[]>([]);
  // design/DESIGN_SYSTEM.md principio 2 (taxa antes de contagem) — auditoria
  // B2: o padrao ao abrir a tela era "total" (contagem absoluta, escala
  // relativa ao recorte filtrado), a unica visao SEM classe fixa validada.
  const [escala, setEscala] = useState<MapScaleMode>("relative");
  const [loading, setLoading] = useState(true);

  // So auto-seleciona o ultimo ano na carga inicial, e so se nenhum ano ja
  // estiver definido (ver dashboard/page.tsx pro mesmo guard e o motivo).
  const anoInicializado = useRef(false);
  useEffect(() => {
    fetchSimAnos(filters.dimensao).then((result) => {
      setAnos(result.anos);
      registrarAnosDisponiveis(result.anos);
      if (!anoInicializado.current && result.anos.length) {
        anoInicializado.current = true;
        setRecorte((current) => (current.ano == null ? { ...current, ano: result.anos.at(-1) } : current));
      }
    });
  }, [filters.dimensao, registrarAnosDisponiveis, setRecorte]);

  useEffect(() => {
    fetchSimTipos(filters.dimensao).then((result) => setTipos(result.tipos));
    fetchSimMunicipios({ dimensao: filters.dimensao }, 1, 200).then((result) => { setMunicipios(result.municipios); setUfs([...new Set(result.municipios.map((row) => row.uf))].sort()); });
  }, [filters.dimensao]);
  useEffect(() => {
    setLoading(true);
    fetchMapa(filters).then((result) => setData(result.dados)).finally(() => setLoading(false));
  }, [filters]);
  const change = (key: string, value: string) => {
    if (key === "dimensao") patchRecorte({ dimensao: value === "residencia" ? "residencia" : "ocorrencia" });
    if (key === "ano") patchRecorte({ ano: value ? Number(value) : undefined });
    if (key === "uf") patchRecorte({ uf: value || undefined, regiao: undefined });
    if (key === "regiao") patchRecorte({ regiao: value || undefined, uf: undefined });
    if (key === "tipo_veiculo") patchRecorte({ tipo_veiculo: value || undefined });
  };
  const total = data.reduce((sum, row) => sum + row.valor, 0);
  const vehicleRateAvailable = data.some((row) => row.taxa_obitos_10mil_veiculos != null);

  useEffect(() => {
    if (!vehicleRateAvailable && escala === "vehicle_rate") setEscala("total");
  }, [escala, vehicleRateAvailable]);
  const chipsRecorte = useMemo(() => {
    const chips = [{ rotulo: "Dimensão", valor: filters.dimensao === "residencia" ? "Residência" : "Ocorrência" }];
    if (filters.uf) chips.push({ rotulo: "UF", valor: filters.uf });
    if (filters.regiao) chips.push({ rotulo: "Região", valor: filters.regiao });
    chips.push({ rotulo: "Ano", valor: filters.ano ? String(filters.ano) : "Todos" });
    if (filters.tipo_veiculo) chips.push({ rotulo: "Veículo", valor: filters.tipo_veiculo });
    return chips;
  }, [filters]);



  const filterDefs = useMemo(
    () => buildFiltrosAgregados({ anos, ufs, tipos, ufSelecionada: filters.uf }),
    [anos, ufs, tipos, filters.uf]
  );

  const filterValues = useMemo(
    () =>
      valoresRecorteFilter(
        filters,
        filterDefs.map((f) => f.key),
        Object.fromEntries(filterDefs.map((f) => [f.key, f.options]))
      ),
    [filters, filterDefs]
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-lg font-bold" style={{ color: "var(--ink)" }}>Mapa SIM</h1>
          <p className="text-xs" style={{ color: "var(--ink-2)" }}>
            Obitos por municipio - {formatNumber(total)} no filtro atual
          </p>
        </div>
        <FilterBar
          filters={filterDefs}
          values={filterValues}
          onChange={change}
          onReset={() => setRecorte({ dimensao: "ocorrencia", ano: anos.at(-1) })}
        />
      </div>
      <BarraDeRecorte chips={chipsRecorte} n={total} aoClicarLink={copiarLinkDoRecorte} />
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setEscala("total")}
            aria-pressed={escala === "total"}
            className={CLASSE_ESCALA}
          >
            Obitos absolutos
          </button>
          <button
            type="button"
            onClick={() => setEscala("relative")}
            aria-pressed={escala === "relative"}
            className={CLASSE_ESCALA}
          >
            Taxa / 100 mil
          </button>
          <button
            type="button"
            onClick={() => setEscala("vehicle_rate")}
            aria-pressed={escala === "vehicle_rate"}
            disabled={!vehicleRateAvailable}
            title={vehicleRateAvailable ? "Taxa calculada com frota SENATRAN" : "Taxa indisponivel sem denominador SENATRAN"}
            className={CLASSE_ESCALA}
          >
            Taxa / 10 mil veiculos
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <BotaoExportarAcademico
            params={{
              tipo: "mapa_coropletico",
              dimensao: filters.dimensao,
              ano: filters.ano,
              uf: filters.uf,
              regiao: filters.regiao,
              tipo_veiculo: filters.tipo_veiculo,
              escala,
              modo_cor: "classes_fixas",
            }}
            rotulo="Mapa PNG (360 DPI)"
            incluirPdf
            incluirSvg
            disabled={loading}
          />
          {escala === "relative" && (
            <BotaoExportarAcademico
              params={{
                tipo: "mapa_coropletico",
                dimensao: filters.dimensao,
                ano: filters.ano,
                uf: filters.uf,
                regiao: filters.regiao,
                tipo_veiculo: filters.tipo_veiculo,
                escala,
                modo_cor: "linear",
              }}
              rotulo="Escala linear (PNG)"
              incluirPdf={false}
              disabled={loading}
            />
          )}
        </div>
      </div>
      {!vehicleRateAvailable && (
        <p className="text-xs" style={{ color: "var(--ink-2)" }}>
          Taxa veicular indisponivel: o denominador SENATRAN ainda nao foi materializado para este recorte.
        </p>
      )}
      <div className="h-[560px] overflow-hidden rounded-xl" style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}>
        {loading ? (
          <div className="flex h-full items-center justify-center text-sm" style={{ color: "var(--ink-2)" }}>
            Carregando mapa...
          </div>
        ) : (
          <MapView
            data={data}
            metrica="obitos"
            dimensao={filters.dimensao}
            ano={filters.ano}
            uf={filters.uf}
            regiao={filters.regiao}
            tipo_veiculo={filters.tipo_veiculo}
            escala={escala}
          />
        )}
      </div>
      <div className="rounded-xl p-4 text-xs" style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)", color: "var(--ink-2)" }}>
        Centroides sao opcionais; a camada cartografica usa prioritariamente os poligonos GeoJSON do IBGE.
        Os municipios sem registro permanecem no mapa em estado neutro. {municipios.length} municipios disponiveis para consulta.
      </div>
    </div>
  );
}
