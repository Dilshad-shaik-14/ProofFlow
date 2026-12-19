"""Normalized hex-grid hotspot generator (D12, F11).

Produces GeoJSON FeatureCollection of flat-top hexagons with raw counts AND
area-normalized density (issues per km^2) so hotspots don't just reflect reporting volume.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from app.models.entities import Issue

SQRT3 = math.sqrt(3.0)
METERS_PER_DEG_LAT = 111_320.0


def _meters_per_deg_lon(lat: float) -> float:
    return max(1.0, 111_320.0 * math.cos(math.radians(lat)))


def _hex_area_km2(radius_m: float) -> float:
    return (3.0 * SQRT3 / 2.0) * (radius_m * radius_m) / 1_000_000.0


def _latlon_to_axial(lat: float, lon: float, ref_lat: float, ref_lon: float, radius_m: float) -> tuple[int, int]:
    x = (lon - ref_lon) * _meters_per_deg_lon(ref_lat)
    y = (lat - ref_lat) * METERS_PER_DEG_LAT
    q = (2.0 / 3.0 * x) / radius_m
    r = (-1.0 / 3.0 * x + SQRT3 / 3.0 * y) / radius_m
    # Cube rounding
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = round(cx), round(cy), round(cz)
    dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry
    return int(rx), int(rz)


def _hex_polygon(q: int, r: int, ref_lat: float, ref_lon: float, radius_m: float) -> list[list[float]]:
    cx = radius_m * (1.5 * q)
    cy = radius_m * (SQRT3 / 2.0 * q + SQRT3 * r)
    m_lon = _meters_per_deg_lon(ref_lat)
    ring: list[list[float]] = []
    for i in range(6):
        angle = math.radians(60 * i)
        vx = cx + radius_m * math.cos(angle)
        vy = cy + radius_m * math.sin(angle)
        lon = ref_lon + vx / m_lon
        lat = ref_lat + vy / METERS_PER_DEG_LAT
        ring.append([round(lon, 6), round(lat, 6)])
    ring.append(ring[0])
    return ring


def build_hotspot_geojson(
    issues: list[Issue],
    *,
    mode: str = "recurring",  # recurring | unresolved | verified_resolved
    hex_radius_m: float = 200.0,
) -> dict[str, Any]:
    filtered: list[Issue] = []
    for iss in issues:
        if mode == "recurring":
            if iss.reopen_count > 0:
                filtered.append(iss)
        elif mode == "unresolved":
            if iss.status in ("reported", "triaged", "assigned", "in_progress", "repair_claimed", "verification", "needs_review"):
                filtered.append(iss)
        elif mode == "verified_resolved":
            if iss.status in ("verified", "monitoring", "closed"):
                filtered.append(iss)
        else:
            filtered.append(iss)

    if not filtered:
        return {
            "type": "FeatureCollection",
            "mode": mode,
            "hex_radius_m": hex_radius_m,
            "hex_area_km2": round(_hex_area_km2(hex_radius_m), 4),
            "total_issues": 0,
            "features": [],
        }

    ref_lat = sum(i.latitude for i in issues) / len(issues)
    ref_lon = sum(i.longitude for i in issues) / len(issues)
    area_km2 = _hex_area_km2(hex_radius_m)

    buckets: dict[tuple[int, int], list[Issue]] = defaultdict(list)
    for iss in filtered:
        key = _latlon_to_axial(iss.latitude, iss.longitude, ref_lat, ref_lon, hex_radius_m)
        buckets[key].append(iss)

    features: list[dict[str, Any]] = []
    for (q, r), bucket in buckets.items():
        count = len(bucket)
        density_per_km2 = round(count / area_km2, 2)
        categories: dict[str, int] = defaultdict(int)
        for iss in bucket:
            categories[iss.category] += 1
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [_hex_polygon(q, r, ref_lat, ref_lon, hex_radius_m)],
                },
                "properties": {
                    "hex_id": f"{q}:{r}",
                    "count": count,
                    "density_per_km2": density_per_km2,
                    "area_km2": round(area_km2, 4),
                    "recurring_count": sum(1 for i in bucket if i.reopen_count > 0),
                    "reopen_total": sum(i.reopen_count for i in bucket),
                    "categories": dict(categories),
                    "sample_refs": [i.reference_code for i in bucket[:4]],
                },
            }
        )

    features.sort(key=lambda f: f["properties"]["density_per_km2"], reverse=True)
    return {
        "type": "FeatureCollection",
        "mode": mode,
        "hex_radius_m": hex_radius_m,
        "hex_area_km2": round(area_km2, 4),
        "total_issues": len(filtered),
        "center": [round(ref_lon, 6), round(ref_lat, 6)],
        "features": features,
    }
