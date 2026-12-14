"""Projeção analítica SIRGAS 2000 / Brazil Polyconic (EPSG:5880) sem dependências GIS pesadas.

Implementa as equações diretas da projeção Policônica Americana no elipsoide GRS 1980
(Snyder, USGS Professional Paper 1395, p. 129) usadas pelo IBGE para mapas do Brasil:

- Elipsoide: GRS 1980 (a = 6378137.0 m, 1/f = 298.257222101)
- Latitude de origem: 0°
- Meridiano central: -54°
- Falso Leste (E0): 5.000.000 m
- Falso Norte (N0): 10.000.000 m

Permite gerar mapas coropléticos e de fluxos em Matplotlib com projeção cartográfica
oficial do IBGE, seta de Norte geográfico e barra de escala métrica sem exigir
GDAL/GEOS/pyproj na imagem Docker da API.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from matplotlib.path import Path as MplPath

# Parâmetros do elipsoide GRS 1980 (SIRGAS 2000) e projeção EPSG:5880.
_A = 6378137.0
_F = 1.0 / 298.257222101
_E2 = 2.0 * _F - _F * _F
_E4 = _E2 * _E2
_E6 = _E4 * _E2

_LON0_RAD = math.radians(-54.0)
_FALSE_EASTING = 5_000_000.0
_FALSE_NORTHING = 10_000_000.0

# Coeficientes da série de arco meridiano M(phi).
_C0 = 1.0 - _E2 / 4.0 - 3.0 * _E4 / 64.0 - 5.0 * _E6 / 256.0
_C2 = 3.0 * _E2 / 8.0 + 3.0 * _E4 / 32.0 + 45.0 * _E6 / 1024.0
_C4 = 15.0 * _E4 / 256.0 + 45.0 * _E6 / 1024.0
_C6 = 35.0 * _E6 / 3072.0


def _meridian_arc(phi: np.ndarray) -> np.ndarray:
    """Distância de arco meridiano M(phi) a partir do Equador, em metros."""
    return _A * (
        _C0 * phi - _C2 * np.sin(2.0 * phi) + _C4 * np.sin(4.0 * phi) - _C6 * np.sin(6.0 * phi)
    )


def project_lonlat(lon: float, lat: float) -> tuple[float, float]:
    """Projeta um par (longitude, latitude) em graus para EPSG:5880 (x, y em metros)."""
    xs, ys = project_lonlat_arrays(np.array([lon], dtype=float), np.array([lat], dtype=float))
    return float(xs[0]), float(ys[0])


def project_lonlat_arrays(lons: np.ndarray, lats: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Projeta vetores de longitude/latitude (graus) para EPSG:5880 (metros)."""
    lon_rad = np.radians(np.asarray(lons, dtype=float))
    lat_rad = np.radians(np.asarray(lats, dtype=float))
    dlon = lon_rad - _LON0_RAD

    near_eq = np.abs(lat_rad) < 1e-10
    safe_lat = np.where(near_eq, 1e-6, lat_rad)

    sin_phi = np.sin(safe_lat)
    cos_phi = np.cos(safe_lat)
    tan_phi = sin_phi / cos_phi
    cot_phi = 1.0 / tan_phi

    n_val = _A / np.sqrt(1.0 - _E2 * sin_phi * sin_phi)
    e_angle = dlon * sin_phi
    m_val = _meridian_arc(safe_lat)

    x_proj = n_val * cot_phi * np.sin(e_angle)
    y_proj = m_val + n_val * cot_phi * (1.0 - np.cos(e_angle))

    x = np.where(near_eq, _A * dlon, x_proj) + _FALSE_EASTING
    y = np.where(near_eq, 0.0, y_proj) + _FALSE_NORTHING
    return x, y


def north_unit_vector(lon: float, lat: float, delta_deg: float = 0.2) -> tuple[float, float]:
    """Vetor unitário apontando para o Norte geográfico em EPSG:5880 no ponto dado."""
    x0, y0 = project_lonlat(lon, lat)
    x1, y1 = project_lonlat(lon, lat + delta_deg)
    vx, vy = x1 - x0, y1 - y0
    norm = math.hypot(vx, vy)
    if norm == 0.0:
        return 0.0, 1.0
    return vx / norm, vy / norm


def choose_scale_bar_km(dx_meters: float) -> int:
    """Escolhe comprimento limpo em km (12% a 25% da largura do mapa)."""
    if dx_meters <= 0:
        return 50
    target_km = (dx_meters / 1000.0) * 0.16
    candidates = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000]
    for c in candidates:
        if c >= target_km:
            return c
    return candidates[-1]


@dataclass(slots=True)
class ProjectedFeature:
    """Feição GeoJSON reprojetada para EPSG:5880 pronta para desenhar em Matplotlib."""

    path: MplPath
    bounds: tuple[float, float, float, float]  # xmin, ymin, xmax, ymax
    rep_point: tuple[float, float]  # (x, y) representativo em EPSG:5880
    rep_lonlat: tuple[float, float]  # (lon, lat) correspondente
    properties: dict[str, Any]


def _ring_area_and_centroid(coords: np.ndarray) -> tuple[float, float, float]:
    """Área absoluta e centroide (shoelace) de um anel 2D fechado ou aberto."""
    if len(coords) < 3:
        return 0.0, float(coords[:, 0].mean()), float(coords[:, 1].mean())
    x = coords[:, 0]
    y = coords[:, 1]
    if x[0] != x[-1] or y[0] != y[-1]:
        x = np.append(x, x[0])
        y = np.append(y, y[0])
    cross = x[:-1] * y[1:] - x[1:] * y[:-1]
    signed_area2 = float(np.sum(cross))
    if abs(signed_area2) < 1e-9:
        return 0.0, float(np.mean(x[:-1])), float(np.mean(y[:-1]))
    cx = float(np.sum((x[:-1] + x[1:]) * cross) / (3.0 * signed_area2))
    cy = float(np.sum((y[:-1] + y[1:]) * cross) / (3.0 * signed_area2))
    return abs(signed_area2) * 0.5, cx, cy


def _ring_signed_area(coords: np.ndarray) -> float:
    x = coords[:, 0]
    y = coords[:, 1]
    if x[0] != x[-1] or y[0] != y[-1]:
        x = np.append(x, x[0])
        y = np.append(y, y[0])
    return 0.5 * float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))


def _project_ring(ring: list[list[float]]) -> tuple[np.ndarray, np.ndarray]:
    arr = np.asarray(ring, dtype=float)
    if arr.ndim != 2 or arr.shape[1] < 2 or len(arr) < 3:
        return np.empty((0, 2), dtype=float), np.empty((0, 2), dtype=float)
    lonlat = arr[:, :2]
    xs, ys = project_lonlat_arrays(lonlat[:, 0], lonlat[:, 1])
    proj = np.column_stack((xs, ys))
    return proj, lonlat


def project_geojson_feature(feature: dict[str, Any]) -> ProjectedFeature | None:
    """Converte uma feição GeoJSON (Polygon/MultiPolygon) em ``ProjectedFeature``."""
    geometry = feature.get("geometry")
    if not geometry:
        return None
    gtype = geometry.get("type")
    raw_coords = geometry.get("coordinates")
    if not raw_coords:
        return None

    polygons: list[list[list[list[float]]]]
    if gtype == "Polygon":
        polygons = [raw_coords]
    elif gtype == "MultiPolygon":
        polygons = raw_coords
    else:
        return None

    vertices_list: list[np.ndarray] = []
    codes_list: list[np.ndarray] = []

    best_area = -1.0
    best_rep = (0.0, 0.0)
    best_lonlat = (-54.0, -14.0)

    xmin = math.inf
    ymin = math.inf
    xmax = -math.inf
    ymax = -math.inf

    for poly in polygons:
        for ring_idx, ring in enumerate(poly):
            proj, lonlat = _project_ring(ring)
            if len(proj) < 3:
                continue

            # Garante orientação consistente para furos em Matplotlib Path (nonzero winding):
            # exterior anti-horário (área > 0), interior horário (área < 0).
            signed = _ring_signed_area(proj)
            if (ring_idx == 0 and signed < 0) or (ring_idx > 0 and signed > 0):
                proj = proj[::-1]
                lonlat = lonlat[::-1]

            # Fecha o anel se necessário.
            if proj[0, 0] != proj[-1, 0] or proj[0, 1] != proj[-1, 1]:
                proj_closed = np.vstack([proj, proj[0]])
            else:
                proj_closed = proj

            codes = np.full(len(proj_closed), MplPath.LINETO, dtype=np.uint8)
            codes[0] = MplPath.MOVETO
            codes[-1] = MplPath.CLOSEPOLY
            vertices_list.append(proj_closed)
            codes_list.append(codes)

            if ring_idx == 0:
                xmin = min(xmin, float(proj[:, 0].min()))
                ymin = min(ymin, float(proj[:, 1].min()))
                xmax = max(xmax, float(proj[:, 0].max()))
                ymax = max(ymax, float(proj[:, 1].max()))

                area, cx, cy = _ring_area_and_centroid(proj)
                if area > best_area:
                    best_area = area
                    best_rep = (cx, cy)
                    _, clon, clat = _ring_area_and_centroid(lonlat)
                    best_lonlat = (clon, clat)

    if not vertices_list:
        return None

    path = MplPath(np.vstack(vertices_list), np.concatenate(codes_list))
    return ProjectedFeature(
        path=path,
        bounds=(xmin, ymin, xmax, ymax),
        rep_point=best_rep,
        rep_lonlat=best_lonlat,
        properties=dict(feature.get("properties") or {}),
    )


def project_feature_collection(geojson: dict[str, Any]) -> list[ProjectedFeature]:
    """Projeta todas as feições válidas de um FeatureCollection GeoJSON."""
    projected: list[ProjectedFeature] = []
    for feature in geojson.get("features") or []:
        pf = project_geojson_feature(feature)
        if pf is not None:
            projected.append(pf)
    return projected
