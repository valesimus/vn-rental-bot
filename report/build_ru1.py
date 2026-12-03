# Сайт для пользователя ru1 (от пользователя 03.12): студия/1 спальня в центре и на севере Нячанга до 7 млн,
# только с понятной ценой (run.keep strict_price), карта + карточки с ключевым по-русски (report/key_facts.py).
# Шаблон — report/ru1_template.html; выход — site_ru1/index.html (его выкладывает notify/netlify.py).
import hashlib
import html
import json
import random
import time
from pathlib import Path

from core.district import district_key
from core.geo import point
from report.key_facts import facts, kind

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site_ru1"
RU_PLACE = {"trung tam": "центр", "bac nha trang": "север", "nam nha trang": "юг", "tay nha trang": "запад"}
# части Нячанга — чипы «район» на сайте; в других городах чип = место из текста
ZONES_NT = {
    "север": {"vinh hai", "vinh phuoc", "vinh tho", "vinh hoa", "pham van dong", "hon chong", "duong de", "bac nha trang",
              "vinh luong", "vinh phuong"},
    "юг": {"phuoc hai", "phuoc long", "phuoc long ii", "vinh nguyen", "vinh truong", "nam nha trang", "le hong phong",
           "ha quang", "song lo", "an vien", "phuoc dong"},
    "запад": {"ngoc hiep", "vinh ngoc", "vinh thanh", "vinh hiep", "vinh trung", "tay nha trang", "duong 23 thang 10",
              "vinh diem trung", "vinh thai"},
}
NORTH = ZONES_NT["север"]
CITY_TXT = {"nhatrang": ("Nha Trang", "Нячанг"), "danang": ("Da Nang", "Дананг"), "hcm": ("Sai Gon", "Хошимин")}


def _body(text):
    t = text or ""
    return t.split("] ", 1)[1] if t.startswith("[") and "] " in t else t


def _zone(key):
    from core import cities
    if cities.CURRENT.get("key") == "nhatrang":
        return next((z for z, keys in ZONES_NT.items() if key in keys), "центр")
    return key.title() if key else "город"


def _texts(cfg):
    """Заголовок и подзаголовок сайта — из фильтра (приложение) или ru1."""
    from core import cities
    from core.kinds import LABELS
    cal, city = CITY_TXT.get(cities.CURRENT.get("key"), (cities.CURRENT.get("name", ""), cities.CURRENT.get("name", "")))
    types = [LABELS[t] for t in cfg.get("types", []) if t in LABELS] or ["студии", "1 спальня"]
    h1 = ' <span class="it">&amp;</span><br>'.join(t.capitalize() for t in types[:2]) + (" …" if len(types) > 2 else "")
    lo, hi = cfg.get("min_price", 0) / 1e6, cfg["max_price"] / 1e6
    where = cfg.get("areas_label") or ("центр и север города" if cfg.get("telegram_link_to") else "весь город")
    lede = (f"{where[:1].upper() + where[1:]}, <b>{lo:g}–{hi:g} млн ₫</b> в месяц. Только объявления "
            f"{'с фото и ' if cfg.get('photo_required', True) else ''}с ценой, написанной в тексте: бот её проверил.")
    return {"__CAL__": cal, "__CITY__": city, "__H1__": h1, "__LEDE__": lede, "__TITLE__": f"{city} · {types[0]}"}


def _urls(a):
    """Фото объявления: главное + остальные из поста (поле images, JSON) — до 4."""
    out = [a.get("image")]
    try:
        out += json.loads(a.get("images") or "[]")
    except ValueError:
        pass
    return [u for u in dict.fromkeys(out) if u and u.startswith("http")][:4]


def _item(a):
    body = _body(a["text"])
    key = district_key(f"{a.get('district') or ''} {a['title']} {body}")
    la, ln, exact = point(a.get("lat"), a.get("lng"), a.get("district"), a["title"], body)
    if la and not exact:  # центр района — чуть разнести метки, чтобы не лежали друг на друге
        rnd = random.Random(int(hashlib.md5(a["id"].encode()).hexdigest()[:8], 16))
        la, ln = la + rnd.uniform(-0.004, 0.004), ln + rnd.uniform(-0.004, 0.004)
    t = a.get("posted_at") or a.get("first_seen") or time.time()
    return {
        "id": a["id"], "u": a["url"], "p": a["price"], "s": a["source"],
        "k": kind({"title": a["title"], "text": body}) or "квартира",
        "d": RU_PLACE.get(key) or (key.title() if key else ""), "z": _zone(key),
        "la": la, "ln": ln, "ex": exact, "src": _urls(a), "i": "", "g": [],
        "f": facts({"title": a["title"], "text": body}),
        "t": int(t), "x": body[:700], "_title": a["title"], "_text": a["text"],
    }


def _thumb(url, out_dir):
    """Фото — копией на сайт (ссылки FB на картинки протухают за дни), до 1400 px, качество 88.
    -> 'img/xxx.jpg' или ''."""
    name = "img/" + hashlib.md5(url.encode()).hexdigest()[:16] + ".jpg"
    f = out_dir / name
    if f.exists():
        return name if f.stat().st_size else ""
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        import io
        import urllib.request
        from PIL import Image, ImageFilter
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGB")
        if min(im.size) < 220:
            raise ValueError("слишком маленькое")  # иконка/аватар, не фото квартиры
        im.thumbnail((1400, 1400), Image.LANCZOS)
        im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))  # чуть резче после сжатия FB
        im.save(f, "JPEG", quality=88, optimize=True, progressive=True)
        return name
    except Exception:
        f.write_bytes(b"")  # не скачалось — больше не пробовать
        return ""


def _dhash(path):
    """Отпечаток фото (64 бита): одинаковые фото в разных постах — повтор (core/dedupe.py)."""
    try:
        from PIL import Image
        im = Image.open(path).convert("L").resize((9, 8))
        px = list(im.getdata())
        return sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1])
    except Exception:
        return None


def build(rows, cfg, out_dir=None):
    """rows — объявления страницы (store.recent). -> путь к index.html. Папка — config "site_dir" (ru1: site_ru1)."""
    out_dir = out_dir or ROOT / cfg.get("site_dir", "site_ru1")
    from concurrent.futures import ThreadPoolExecutor
    from core import dedupe
    items = [_item(a) for a in rows if a.get("price")]
    jobs = [(it, u) for it in items for u in it["src"]]
    with ThreadPoolExecutor(8) as ex:
        names = list(ex.map(lambda j: _thumb(j[1], out_dir), jobs))
    for (it, _), name in zip(jobs, names):
        if name:
            if not it["i"]:
                it["i"] = name
            elif len(it["g"]) < 3:
                it["g"].append(name)
    items = [it for it in items if it["i"]]  # без фото не показываем (от пользователя 03.12: «фото обязательно»)
    items.sort(key=lambda x: -x["t"])
    # повторы: та же цена + похожий текст / телефон / то же фото (от пользователя 03.12)
    hashes = {it["id"]: _dhash(out_dir / it["i"]) for it in items}
    groups = dedupe.group([{"price": it["p"], "title": it["_title"], "text": it["_text"], "_it": it} for it in items],
                          img_hash=lambda r: hashes.get(r["_it"]["id"]))
    items = []
    for g in groups:
        head = g[0]["_it"]
        head["dups"] = len(g) - 1
        for other in g[1:]:  # фото повторов — в коллаж главного
            for name in [other["_it"]["i"]] + other["_it"]["g"]:
                if len(head["g"]) < 3 and name not in head["g"] and name != head["i"]:
                    head["g"].append(name)
        items.append(head)
    for it in items:
        for k in ("src", "_title", "_text"):
            it.pop(k, None)
    tpl = (ROOT / "report" / "ru1_template.html").read_text(encoding="utf-8")
    for k, v in _texts(cfg).items():
        tpl = tpl.replace(k, v)
    page = (tpl.replace("__DATA__", json.dumps(items, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__UPDATED__", time.strftime("%d.%m %H:%M"))
            .replace("__MAX__", f"{cfg['max_price'] / 1e6:g}")
            .replace("__COUNT__", str(len(items))))
    out_dir.mkdir(exist_ok=True)
    path = out_dir / "index.html"
    path.write_text(page, encoding="utf-8")
    return path


if __name__ == "__main__":  # python -m report.build_ru1 — собрать из базы без прохода
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    from core import profile, store
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    pc = profile.apply(cfg, "ru1")
    con = store.connect()
    print(build(store.recent(con, pc["max_age_days"]), pc), html.escape(""))
