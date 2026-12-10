"use client";

import "leaflet/dist/leaflet.css";

import { CircleMarker, MapContainer, TileLayer, Tooltip, useMapEvents } from "react-leaflet";

export type PropsMapa = {
  sede?: { lat: number; lon: number } | null;
  puntos?: { lat: number; lon: number; aproximada?: boolean }[];
  alHacerClic?: (lat: number, lon: number) => void;
  alto?: number;
};

const CIUDAD_DE_GUATEMALA: [number, number] = [14.62, -90.53];

function Clics({ alHacerClic }: { alHacerClic: (lat: number, lon: number) => void }) {
  useMapEvents({ click: (e) => alHacerClic(e.latlng.lat, e.latlng.lng) });
  return null;
}

/** Mapa con teselas de OpenStreetMap (sin Google, D-02). Círculos en vez de íconos: no necesita imágenes. */
export default function MapaLeaflet({ sede, puntos = [], alHacerClic, alto = 360 }: PropsMapa) {
  return (
    <MapContainer
      center={sede ? [sede.lat, sede.lon] : CIUDAD_DE_GUATEMALA}
      zoom={12}
      scrollWheelZoom={false}
      style={{ height: alto, width: "100%" }}
      className={`rounded-lg border ${alHacerClic ? "cursor-crosshair" : ""}`}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {alHacerClic && <Clics alHacerClic={alHacerClic} />}
      {puntos.map((p, i) => (
        <CircleMarker
          key={i}
          center={[p.lat, p.lon]}
          radius={4}
          pathOptions={{ color: p.aproximada ? "#9ca3af" : "#2563eb", weight: 1, fillOpacity: 0.6 }}
        />
      ))}
      {sede && (
        <CircleMarker center={[sede.lat, sede.lon]} radius={9} pathOptions={{ color: "#dc2626", fillOpacity: 0.9 }}>
          <Tooltip permanent direction="top">Sede</Tooltip>
        </CircleMarker>
      )}
    </MapContainer>
  );
}
