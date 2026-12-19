"use client";

import { useEffect, useRef, useState } from "react";
import { Layers, MapPin, Info } from "lucide-react";
import { api, HotspotFeature, HotspotGeoJSON } from "@/api/client";
import "maplibre-gl/dist/maplibre-gl.css";

const MODE_META = {
  recurring: { label: "Recurring", fill: "#E11D48", desc: "Defects reopened inside warranty window" },
  unresolved: { label: "Unresolved", fill: "#D97706", desc: "Open, assigned, or flagged for review" },
  verified_resolved: { label: "Verified-resolved", fill: "#0F766E", desc: "Verified, monitoring, or closed" },
} as const;

export default function HotspotsPage() {
  const [mode, setMode] = useState<"recurring" | "unresolved" | "verified_resolved">("recurring");
  const [data, setData] = useState<HotspotGeoJSON | null>(null);
  const [selectedHex, setSelectedHex] = useState<HotspotFeature | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<import("maplibre-gl").Map | null>(null);

  useEffect(() => {
    setSelectedHex(null);
    api.hotspots(mode, 180).then(setData).catch(() => {});
  }, [mode]);

  useEffect(() => {
    if (!data || !mapContainerRef.current) return;
    let disposed = false;

    const init = async () => {
      try {
        const maplibregl = (await import("maplibre-gl")).default;
        if (disposed || !mapContainerRef.current) return;

        if (!mapRef.current) {
          const map = new maplibregl.Map({
            container: mapContainerRef.current,
            style: process.env.NEXT_PUBLIC_MAP_STYLE_URL || "https://tiles.openfreemap.org/styles/positron",
            center: data.center || [77.6416, 12.9718],
            zoom: 15,
            attributionControl: { compact: true },
          });
          mapRef.current = map;

          map.on("load", () => {
            if (!map.getSource("hotspots")) {
              map.addSource("hotspots", { type: "geojson", data: data as unknown as GeoJSON.FeatureCollection });
              map.addLayer({
                id: "hotspots-fill",
                type: "fill",
                source: "hotspots",
                paint: {
                  "fill-color": MODE_META[mode].fill,
                  "fill-opacity": [
                    "interpolate",
                    ["linear"],
                    ["get", "density_per_km2"],
                    0, 0.18,
                    25, 0.45,
                    60, 0.72,
                  ],
                },
              });
              map.addLayer({
                id: "hotspots-outline",
                type: "line",
                source: "hotspots",
                paint: {
                  "line-color": MODE_META[mode].fill,
                  "line-width": 2,
                },
              });
              map.on("click", "hotspots-fill", (e) => {
                const feat = e.features?.[0];
                if (feat) setSelectedHex(feat as unknown as HotspotFeature);
              });
            }
          });
        } else {
          const map = mapRef.current;
          const src = map.getSource("hotspots") as import("maplibre-gl").GeoJSONSource | undefined;
          if (src) {
            src.setData(data as unknown as GeoJSON.FeatureCollection);
            map.setPaintProperty("hotspots-fill", "fill-color", MODE_META[mode].fill);
            map.setPaintProperty("hotspots-outline", "line-color", MODE_META[mode].fill);
          }
        }
      } catch {
        // Fallback table/grid below remains fully interactive even without WebGL/tiles
      }
    };

    init();
    return () => {
      disposed = true;
    };
  }, [data, mode]);

  useEffect(() => {
    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Normalized hotspot map</h1>
          <p className="text-sm text-slate-600">
            Area-normalized hex grid (defects per km²) powered by MapLibre GL &amp; OpenStreetMap tiles.
          </p>
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Hotspot layer toggle">
          {(Object.keys(MODE_META) as Array<keyof typeof MODE_META>).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                mode === m
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {MODE_META[m].label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 pf-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <Layers className="h-4 w-4 text-civic-700" aria-hidden="true" />
              {MODE_META[mode].label}: {MODE_META[mode].desc}
            </span>
            <span className="font-mono text-[11px] text-slate-500">
              hex area ≈ {data?.hex_area_km2 ?? 0.08} km²
            </span>
          </div>
          <div ref={mapContainerRef} className="h-[460px] w-full bg-slate-100" aria-label="Interactive hex-grid hotspot map" />
        </div>

        <div className="space-y-4">
          <div className="pf-card p-5 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <Info className="h-3.5 w-3.5" aria-hidden="true" /> Why normalize by area?
            </div>
            <p className="text-xs leading-relaxed text-slate-600">
              Raw complaint heatmaps mostly reflect where more residents report. Normalizing counts per km²
              highlights genuine recurring failure clusters (Decision D12).
            </p>
          </div>

          <div className="pf-card p-5 space-y-3">
            <h2 className="text-sm font-bold text-slate-900">
              Active hex cells ({data?.features.length || 0})
            </h2>
            {!data || data.features.length === 0 ? (
              <p className="text-xs text-slate-500">No issues match this filter.</p>
            ) : (
              <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
                {data.features.map((f) => {
                  const p = f.properties;
                  const active = selectedHex?.properties.hex_id === p.hex_id;
                  return (
                    <button
                      key={p.hex_id}
                      type="button"
                      onClick={() => setSelectedHex(f)}
                      className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                        active ? "border-civic-700 bg-civic-50" : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between font-semibold text-slate-900">
                        <span className="inline-flex items-center gap-1 font-mono">
                          <MapPin className="h-3.5 w-3.5 text-civic-700" aria-hidden="true" /> Hex {p.hex_id}
                        </span>
                        <span className="text-rose-700">{p.density_per_km2} / km²</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-slate-600">
                        <span>Count: <strong>{p.count}</strong></span>
                        <span>Reopens: <strong>{p.reopen_total}</strong></span>
                        <span className="font-mono">{p.sample_refs.join(", ")}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
