"use client";

import dynamic from "next/dynamic";

import type { PropsMapa } from "./mapa-leaflet";

/** Leaflet lee `window` al importarse: se carga solo en el navegador. */
const MapaLeaflet = dynamic(() => import("./mapa-leaflet"), {
  ssr: false,
  loading: () => <div className="h-[360px] w-full animate-pulse rounded-lg border bg-muted" />,
});

export function Mapa(props: PropsMapa) {
  return <MapaLeaflet {...props} />;
}

export type { CorredorMapa, PropsMapa, PuntoMapa } from "./mapa-leaflet";
