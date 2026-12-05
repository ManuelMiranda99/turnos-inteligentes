"""Genera el mapa de revisión de corredores (F1, tarea 3).

Lee config/corredores_geometria.json (generado por scripts/construir_geometria.py) y dibuja
los 10 tramos: ida (entrada, línea continua) y vuelta (salida, línea punteada) de cada corredor.

Dos salidas:

    uv run python scripts/mapa_corredores.py
        -> docs/corredores_mapa.html (sin llave; fondo Esri). Este SÍ se sube a git.

    uv run python scripts/mapa_corredores.py --carto
        -> docs/corredores_mapa_local.html (fondo CARTO con tu llave de .env).
           Está en .gitignore: NO se sube nunca.

La llave se lee de la variable CARTO_API_KEY del entorno o del .env de la raíz. Es gratis en
https://carto.com/basemaps/apikey (no comercial, hasta 5M teselas/mes). Ojo: las teselas ráster
de CARTO exigen llave desde el 25-sep-2026; sin ella muestran una marca de agua.

No usa Google (D-02): el ruteo es OSRM sobre OpenStreetMap; solo el fondo de la revisión cambia.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GEOMETRIA = RAIZ / "config" / "corredores_geometria.json"
SALIDA_PUBLICA = RAIZ / "docs" / "corredores_mapa.html"
SALIDA_LOCAL = RAIZ / "docs" / "corredores_mapa_local.html"

COLORES = ["#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00", "#a65628", "#f781bf", "#999999"]

ATRIBUCION_CARTO = ('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
                    'contributors, &copy; <a href="https://carto.com/attributions">CARTO</a>')
ATRIBUCION_ESRI = ('Tiles &copy; Esri &mdash; &copy; OpenStreetMap contributors')

# No se usan las teselas de tile.openstreetmap.org: al abrir el HTML como file:// no hay un
# Referer válido y los servidores voluntarios de OSM responden 403 (política de uso:
# https://osm.wiki/Blocked). Esri sirve sin llave; CARTO se usa solo en la copia local.
TESELAS_ESRI = [{
    "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    "atribucion": ATRIBUCION_ESRI,
    "subdominios": "abc",
    "max_zoom": 19,
}]


def teselas_carto(llave: str) -> list[dict]:
    return [{
        "url": "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png?key=" + llave,
        "atribucion": ATRIBUCION_CARTO,
        "subdominios": "abcd",
        "max_zoom": 20,
    }, *TESELAS_ESRI]


def leer_env() -> dict[str, str]:
    """Lee el .env de la raíz sin dependencias; el entorno real manda."""
    valores: dict[str, str] = {}
    ruta = RAIZ / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip().strip('"').strip("'")
    valores.update({k: v for k, v in os.environ.items() if k in valores or k == "CARTO_API_KEY"})
    return valores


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


def generar_html(corredores: list[dict], teselas: list[dict], con_llave: bool) -> str:
    data_json = json.dumps(corredores, ensure_ascii=False, separators=(",", ":"))
    teselas_json = json.dumps(teselas, ensure_ascii=False, separators=(",", ":"))
    aviso_inicial = (
        "" if con_llave else
        '<div class="nota">Fondo Esri sin llave. Para CARTO con tu llave, genera la copia local: '
        '<code>uv run python scripts/mapa_corredores.py --carto</code>.</div>'
    )
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Corredores F1 · ida y vuelta</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
  html,body,#map{{height:100%;margin:0}}
  #map{{background:#f2f2f2}}
  .leyenda{{background:#fff;padding:10px 12px;line-height:1.55;border-radius:6px;
    box-shadow:0 1px 4px rgba(0,0,0,.35);font:13px/1.4 system-ui,sans-serif;max-width:300px}}
  .leyenda b{{font-size:14px}}
  .leyenda .nota{{color:#555;font-size:11.5px;margin-top:6px}}
  .leyenda code{{font-size:10.5px;background:#eee;padding:0 2px}}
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
    'Los puntos marcan origen y destino de la ida.</div>{aviso_inicial}' +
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
    parser = argparse.ArgumentParser(description="Genera el mapa de revisión de corredores F1.")
    parser.add_argument("--carto", action="store_true",
                        help="usar CARTO con CARTO_API_KEY y escribir la copia local (ignorada por git)")
    parser.add_argument("--salida", type=Path, default=None,
                        help="ruta de salida (por defecto la pública, o la local con --carto)")
    args = parser.parse_args()

    corredores = cargar_corredores()
    if args.carto:
        llave = (os.environ.get("CARTO_API_KEY") or leer_env().get("CARTO_API_KEY", "")).strip()
        if not llave:
            raise SystemExit(
                "Falta CARTO_API_KEY. Agrégala a .env (raíz del repo) o expórtala:\n"
                "  CARTO_API_KEY=tu_llave uv run python scripts/mapa_corredores.py --carto\n"
                "La llave es gratis en https://carto.com/basemaps/apikey"
            )
        teselas = teselas_carto(llave)
        salida = args.salida or SALIDA_LOCAL
        if salida.resolve() == SALIDA_PUBLICA.resolve():
            raise SystemExit("No escribas la llave en docs/corredores_mapa.html: ese archivo va a git.")
    else:
        teselas = TESELAS_ESRI
        salida = args.salida or SALIDA_PUBLICA

    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(generar_html(corredores, teselas, con_llave=args.carto), encoding="utf-8")
    print(f"Escrito: {salida}")
    print(f"Fondo: {'CARTO (con llave, copia local)' if args.carto else 'Esri (sin llave)'}")
    for c in corredores:
        print(f"  {c['id']:22} {c['dist_km']:6.2f} km  {len(c['coords']):4d} puntos (x2 sentidos)")
    print("Abrir en el navegador y revisar que los 10 tramos sigan las calles del corredor.")


if __name__ == "__main__":
    main()
