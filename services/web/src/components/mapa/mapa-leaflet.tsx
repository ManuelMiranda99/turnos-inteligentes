"use client";

import "leaflet/dist/leaflet.css";

import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMapEvents } from "react-leaflet";

import { GRIS_SIN_DATO, NARANJA_CORREDOR } from "@/lib/colores";

export type PuntoMapa = {
  lat: number;
  lon: number;
  aproximada?: boolean;
  /** Color del círculo; si falta, azul (o gris si la ubicación es aproximada). */
  color?: string;
  /** Texto al pasar el cursor (código, zona, horas…). */
  etiqueta?: string;
};

export type CorredorMapa = { id: string; nombre: string; puntos: [number, number][] };

export type PropsMapa = {
  sede?: { lat: number; lon: number } | null;
  puntos?: PuntoMapa[];
  corredores?: CorredorMapa[];
  alHacerClic?: (lat: number, lon: number) => void;
  alto?: number;
};

const CIUDAD_DE_GUATEMALA: [number, number] = [14.62, -90.53];

function Clics({ alHacerClic }: { alHacerClic: (lat: number, lon: number) => void }) {
  useMapEvents({ click: (e) => alHacerClic(e.latlng.lat, e.latlng.lng) });
  return null;
}

/** Mapa con teselas de OpenStreetMap (sin Google, D-02). Círculos en vez de íconos: no necesita imágenes. */
export default function MapaLeaflet({ sede, puntos = [], corredores = [], alHacerClic, alto = 360 }: PropsMapa) {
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
        // En gris: las carreteras de OSM son naranjas y se confundirían con los corredores
        className="mosaico-gris"
      />
      {alHacerClic && <Clics alHacerClic={alHacerClic} />}
      {corredores.map((c) => (
        <Polyline key={c.id} positions={c.puntos} pathOptions={{ color: NARANJA_CORREDOR, weight: 5, opacity: 0.75 }}>
          <Tooltip sticky>{c.nombre}</Tooltip>
        </Polyline>
      ))}
      {puntos.map((p, i) => (
        <CircleMarker
          key={i}
          center={[p.lat, p.lon]}
          radius={5}
          pathOptions={{
            color: "#ffffff",
            weight: 1,
            fillColor: p.color ?? (p.aproximada ? GRIS_SIN_DATO : "#2563eb"),
            fillOpacity: 0.85,
          }}
        >
          {p.etiqueta && <Tooltip>{p.etiqueta}</Tooltip>}
        </CircleMarker>
      ))}
      {sede && (
        <CircleMarker center={[sede.lat, sede.lon]} radius={9} pathOptions={{ color: "#dc2626", fillOpacity: 0.9 }}>
          <Tooltip permanent direction="top">Sede</Tooltip>
        </CircleMarker>
      )}
    </MapContainer>
  );
}
