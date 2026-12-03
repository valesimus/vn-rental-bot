# Версия страниц для ссылки (Artifact на claude.ai): там нельзя грузить картинки и стили с чужих сайтов,
# поэтому фото объявлений (уменьшенные) и карта города (тайлы z11–14) встраиваются в страницу, Leaflet CSS — внутрь.
# Вход: listings.html, listings_<профиль>.html (готовые). Выход: share/index.html (комнаты) и share/<профиль>.html.
# Запуск: python -m report.share   (затем публикация — Claude, инструмент Artifact)
import base64
import hashlib
import io
import json
import math
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "share"
CACHE = ROOT / "data" / "share_cache"
TILE = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
LEAFLET_CSS = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css"


def _get(url, timeout=20):
    """Скачать с кэшем на диске (повторная сборка не качает заново)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / hashlib.md5(url.encode()).hexdigest()
    if f.exists():
        return f.read_bytes() or None
    try:
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout).read()
    except Exception:
        data = b""  # битая/просроченная ссылка — запомнить, не качать снова
    f.write_bytes(data)
    return data or None


def _jpeg(data, width, q):
    try:
        im = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        return None
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _xy(lat, lng, z):
    n = 2 ** z
    return (int((lng + 180) / 360 * n),
            int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n))


def tiles(bbox, zooms=range(11, 15)):
    """{"z/x/y": dataURI} для рамки города."""
    lat0, lat1, lng0, lng1 = bbox
    keys = []
    for z in zooms:
        x0, y0 = _xy(lat1, lng0, z)
        x1, y1 = _xy(lat0, lng1, z)
        keys += [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    with ThreadPoolExecutor(6) as ex:
        raw = list(ex.map(lambda k: _get(TILE.format(z=k[0], x=k[1], y=k[2])), keys))
    return {f"{z}/{x}/{y}": _jpeg(d, 256, 55) for (z, x, y), d in zip(keys, raw) if d}


def convert(html, tile_map, links, main=True):
    """HTML страницы бота -> HTML для ссылки."""
    m = re.search(r"const ADS = (.*?), KMCOST = ", html, re.S)
    ads = json.loads(m.group(1))
    with ThreadPoolExecutor(8) as ex:
        imgs = list(ex.map(lambda a: _get(a["i"], 12) if a.get("i") else None, ads))
    for a, d in zip(ads, imgs):
        a["i"] = _jpeg(d, 300, 55) if d else None
    data = json.dumps(ads, ensure_ascii=False).replace("</", "<\\/")
    html = html[:m.start(1)] + data + html[m.end(1):]
    css = _get(LEAFLET_CSS).decode("utf-8")
    html = html.replace(f'<link rel="stylesheet" href="{LEAFLET_CSS}">', f"<style>{css}</style>")
    # карта: встроенные тайлы, ближе z14 — растянутые
    tl = re.search(r"L\.tileLayer\('[^']+',\s*\{maxZoom: 19, attribution: 'Tiles © Esri'\}\)", html)
    html = html[:tl.start()] + ("new (L.TileLayer.extend({getTileUrl: c => TILES[c.z + '/' + c.x + '/' + c.y] || ''}))"
                                "('', {minZoom: 11, maxNativeZoom: 14, maxZoom: 17, attribution: 'Tiles © Esri'})") + html[tl.end():]
    html = html.replace("const ADS = ", "const TILES = " + json.dumps(tile_map) + ";\nconst ADS = ", 1)
    for old, new in links.items():
        html = html.replace(f'href="{old}"', f'href="{new}"')
    if not main:  # второстепенная страница публикуется как есть — оставить свою обёртку <!doctype>
        return html.strip().replace("�", "")
    html = re.sub(r"<title>[^<]*</title>", "<title>Жильё во Вьетнаме</title>", html, count=1)
    # обёртку <html>/<head>/<body> главной страницы ставит сам Artifact
    html = re.sub(r"<!doctype html>\s*<html[^>]*>\s*<head>\s*<meta charset=\"utf-8\">\s*<meta name=\"viewport\"[^>]*>", "", html, flags=re.I)
    html = re.sub(r"</head>\s*<body>", "", html).replace("</body>", "").replace("</html>", "")
    return html.strip().replace("�", "")  # битые символы из чужих текстов — Artifact их не принимает


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from core import cities
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    web = "--web" in sys.argv  # для обычного хостинга (не Claude): у всех страниц своя обёртка <!doctype>, папка share_web/
    out_dir = ROOT / "share_web" if web else OUT
    out_dir.mkdir(exist_ok=True)
    shown = [k for k, v in cfg.get("profiles", {}).items() if not v.get("hidden")]  # hidden — город больше не ищем
    pages = {"listings.html": "index.html"} | {f"listings_{k}.html": f"{k}.html" for k in shown}
    tmaps = {}  # у профиля может быть свой город (Нячанг) — своя карта
    for (src, dst), key in zip(pages.items(), [""] + shown):
        f = ROOT / src
        if not f.exists():
            continue
        city = (cfg["profiles"][key].get("city") if key else None) or cfg["city"]
        if city not in tmaps:
            tmaps[city] = tiles(cities.CITIES[city]["bbox"])
            print(f"тайлов карты {city}:", len(tmaps[city]))
        tm = tmaps[city]
        out = convert(f.read_text(encoding="utf-8"), tm, pages, main=dst == "index.html" and not web)
        if web:
            out = re.sub(r"<title>[^<]*</title>", "<title>Жильё во Вьетнаме</title>", out, count=1) if dst == "index.html" else out
        (out_dir / dst).write_text(out, encoding="utf-8")
        print(f"{dst}: {len(out.encode()) / 1e6:.1f} МБ")


if __name__ == "__main__":
    main()
