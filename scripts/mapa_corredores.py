"""Genera docs/corredores_mapa.html para revisar la geometría de los corredores (F1, tarea 3).

Lee config/corredores_geometria.json (generado por scripts/construir_geometria.py) y dibuja
los 10 tramos: ida (entrada, línea continua) y vuelta (salida, línea punteada) de cada corredor.

No usa Google (D-02). El fondo usa teselas de OpenStreetMap/CARTO/Esri con atribución y
cadenas de respaldo: algunas redes bloquean tile.openstreetmap.org con 403 y el mapa debe
seguir sirviendo para revisar la geometría (aunque sea sin calles de fondo).

    uv run python scripts/mapa_corredores.py
    # luego abrir docs/corredores_mapa.html en el navegador
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GEOMETRIA = RAIZ / "config" / "corredores_geometria.json"
SALIDA = RAIZ / "docs" / "corredores_mapa.html"

COLORES = ["#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00", "#a65628", "#f781bf", "#999999"]

# No se usan las teselas de tile.openstreetmap.org: al abrir el HTML como file:// no hay un
# Referer válido y los servidores voluntarios de OSM responden 403 (política de uso:
# https://osm.wiki/Blocked). CARTO y Esri sí permiten este uso de revisión con atribución.
# Si ninguno carga, el mapa queda en blanco pero los corredores se ven igual.
TESELAS = [
    {
        "url": "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        "atribucion": "&copy; OpenStreetMap contributors &copy; CARTO",
        "subdominios": "abcd",
        "max_zoom": 20,
    },
    {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        "atribucion": "Tiles &copy; Esri &mdash; OpenStreetMap contributors",
        "subdominios": "abc",
        "max_zoom": 19,
    },
]


def cargar_corredores() -> list[dict]:
    datos = json.loads(GEOMETRIA.read_text(encoding="utf-8"))
    corredores = datos["corredores"]
    if not corredores:
        raise SystemExit(f"Sin corredores en {GEOMETRIA}")
    return [
        {
            "id": c["id"],
            "nombre": c["nombre"],
            "coords": c["puntos"],
            "dist_km": c["distancia_m"] / 1000,
            "color": COLORES[i % len(COLORES)],
        }
        for i, c in enumerate(corredores)
    ]


def generar_html(corredores: list[dict]) -> str:
    data_json = json.dumps(corredores, ensure_ascii=False, separators=(",", ":"))
    teselas_json = json.dumps(TESELAS, ensure_ascii=False, separators=(",", ":"))
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Corredores F1 · ida y vuelta</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
  html,body,#map{{height:100%;margin:0}}
  #map{{background:#f2f2f2}}
  .leyenda{{background:#fff;padding:10px 12px;line-height:1.55;border-radius:6px;
    box-shadow:0 1px 4px rgba(0,0,0,.35);font:13px/1.4 system-ui,sans-serif;max-width:290px}}
  .leyenda b{{font-size:14px}}
  .leyenda .nota{{color:#555;font-size:11.5px;margin-top:6px}}
  .aviso{{background:#fff3cd;border:1px solid #e0b400;padding:6px 9px;border-radius:4px;
    font:12px system-ui,sans-serif;margin-top:6px;display:none}}
</style>
</head><body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const corredores = {data_json};
const teselas = {teselas_json};

const mapa = L.map('map', {{zoomControl: true}}).setView([14.59, -90.51], 12);

let proveedor = 0;
function ponerFondo() {{
  if (proveedor >= teselas.length) {{
    const aviso = document.querySelector('.aviso');
    aviso.style.display = 'block';
    aviso.textContent = 'No se pudieron cargar las teselas de fondo. Los corredores siguen visibles sobre fondo blanco.';
    return;
  }}
  const t = teselas[proveedor++];
  const capa = L.tileLayer(t.url, {{
    attribution: t.atribucion,
    subdomains: t.subdominios,
    maxZoom: t.max_zoom,
  }}).addTo(mapa);
  let errores = 0;
  capa.on('tileerror', () => {{
    errores += 1;
    if (errores >= 4) {{ mapa.removeLayer(capa); ponerFondo(); }}
  }});
}}
ponerFondo();

const leyenda = L.control({{position: 'bottomright'}});
leyenda.onAdd = function () {{
  const caja = L.DomUtil.create('div', 'leyenda');
  caja.innerHTML = '<b>Corredores F1 · 10 tramos</b><br>' +
    '<span style="letter-spacing:1px">━━</span> entrada (ida)<br>' +
    '<span style="letter-spacing:1px">╌╌</span> salida (vuelta)<br><br>';
  corredores.forEach(c => {{
    caja.innerHTML += '<span style="color:' + c.color + '">&#9632;</span> ' + c.id +
      ' (' + c.dist_km.toFixed(2) + ' km)<br>';
  }});
  caja.innerHTML += '<div class="nota">Geometría OSRM sobre OpenStreetMap (ODbL). ' +
    'Los puntos marcan origen y destino de la ida.</div>' +
    '<div class="aviso"></div>';
  return caja;
}};
leyenda.addTo(mapa);

const limites = [];
corredores.forEach(c => {{
  // Ida: geometría tal como la devuelve OSRM (origen → destino = entrada).
  L.polyline(c.coords, {{color: c.color, weight: 5, opacity: 0.9}})
    .addTo(mapa)
    .bindPopup('<b>' + c.nombre + '</b><br>' + c.id + ' · entrada (ida)<br>' +
               c.dist_km.toFixed(2) + ' km · ' + c.coords.length + ' puntos');
  // Vuelta: misma calle en sentido contrario (salida), punteada para distinguirla.
  L.polyline([...c.coords].reverse(), {{color: c.color, weight: 3, opacity: 0.85, dashArray: '7 9'}})
    .addTo(mapa)
    .bindPopup('<b>' + c.nombre + '</b><br>' + c.id + ' · salida (vuelta)<br>' +
               c.dist_km.toFixed(2) + ' km');
  L.circleMarker(c.coords[0], {{radius: 5, color: c.color, fillColor: '#fff', fillOpacity: 1, weight: 2}})
    .addTo(mapa).bindTooltip(c.id + ' · origen (ida)');
  L.circleMarker(c.coords[c.coords.length - 1], {{radius: 5, color: c.color, fillOpacity: 1}})
    .addTo(mapa).bindTooltip(c.id + ' · destino (ida)');
  limites.push(...c.coords);
}});
mapa.fitBounds(L.latLngBounds(limites).pad(0.08));
</script></body></html>
"""


def main() -> None:
    corredores = cargar_corredores()
    SALIDA.write_text(generar_html(corredores), encoding="utf-8")
    print(f"Escrito: {SALIDA}")
    for c in corredores:
        print(f"  {c['id']:22} {c['dist_km']:6.2f} km  {len(c['coords']):4d} puntos (x2 sentidos)")
    print("Abrir en el navegador y revisar que los 10 tramos sigan las calles del corredor.")


if __name__ == "__main__":
    main()
