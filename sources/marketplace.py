# Facebook Marketplace: раздел «Аренда недвижимости» и поиск по словам, сортировка «сначала новые».
# Город и радиус берутся из настроек Marketplace в аккаунте (сейчас «Нячанг, 4 км») — менять там, на facebook.com/marketplace.
# Особенность: многие пишут цену в тысячах («9 000 ₫» = 9 млн) — пересчитываем. Нужен вход в Facebook (sources/login.py).
import json
import random
import re
import time
import urllib.parse
from pathlib import Path

from core import cities
from core.district import district, plain
from core.filters import is_junk
from core.price import rent_price
from sources.browser import open_browser
from sources.login import has_cookie

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.facebook.com/marketplace/category/"
SORT = "sortBy=creation_time_descend&exact=false&maxPrice={hi}"

_ITEMS = """() => Array.from(document.querySelectorAll('a[href*="/marketplace/item/"]')).map(a => ({
  h: a.href.split('?')[0], lines: a.innerText.split('\\n').map(s => s.trim()).filter(Boolean),
  img: (a.querySelector('img') || {}).src || null}))"""

_BADGES = ["недавно опубликовано", "just listed", "moi dang", "vua dang"]
# в результатах поиска оставляем только аренду (поиск «studio» находит и дроны, и аквариумы)
_RENTISH = re.compile(r"(?<![a-z])(thue|phong|can ho|nha|tro|studio|stu|apartment|room|rent|house|villa|chdv|homestay|"
                      r"\d ?pn|phong ngu|kho|xuong|mat bang|warehouse)(?![a-z])|квартир|дом|аренд|сда[её]т|студи|склад|ангар")
_FLAT = re.compile(r"can ho|phong ngu|\d ?pn|apartment|studio|house|nha nguyen can|villa|квартир|дом")
_SALE = re.compile(r"(?<![a-z])(ban nha|ban day|ban dat|can ban|ban gap|ban can|sang nhuong|for sale)(?![a-z])")


def _urls(cfg):
    hi = cfg["max_price"]
    slug = cities.CURRENT.get("mp_slug")  # город в адресе — не зависит от места в настройках аккаунта
    base = f"https://www.facebook.com/marketplace/{slug}/" if slug else BASE
    beds = f"&minBedrooms={cfg['mp_min_bedrooms']}&minPrice={cfg['min_price']}" if cfg.get("mp_min_bedrooms") else ""  # профиль 2pn
    out = [f"{base}propertyrentals?{SORT.format(hi=hi)}{beds}"]
    for q in cfg.get("mp_queries", []):
        out.append(f"{base}search/?query={urllib.parse.quote(q)}&{SORT.format(hi=hi)}")
    return out


def _money(line):
    """'3 800 000 ₫' -> 3800000; '9 000 ₫' -> 9000000 (цена в тысячах); 'Бесплатно' -> None."""
    m = re.search(r"(\d[\d\s.,  ]*)\s*₫", line)
    if not m:
        return None
    v = int(re.sub(r"\D", "", m.group(1)) or 0)
    if v <= 0:
        return None
    if v < 100:  # «3 ₫» — в миллионах
        v *= 1_000_000
    elif v < 100_000:  # «9 000 ₫» — в тысячах
        v *= 1000
    return v


def _to_ad(item, search=False):
    lines = [l for l in item["lines"] if plain(l) not in _BADGES]
    price_i = next((i for i, l in enumerate(lines) if "₫" in l or plain(l) in ("бесплатно", "mien phi", "free")), None)
    if price_i is None or price_i + 1 >= len(lines):
        return None
    title = lines[price_i + 1]
    place = lines[price_i + 2] if price_i + 2 < len(lines) else ""
    pt = plain(title)
    if _SALE.search(pt) or (search and not _RENTISH.search(pt)):
        return None  # продажа или вообще не аренда
    note = ""
    price = rent_price(title)  # цена в заголовке — её пишет хозяин
    from_field = price is None
    if price is None:
        # поле цены часто врёт (1,2 млн при «12 triệu» в описании). Правило (от пользователя): цена — только из
        # текста объявления; до открытия описания цены нет, поле — подсказка в «Непонятном». Уточнит _with_details.
        fp = _money(lines[price_i])
        price = None
        if fp:
            note = f"\nЦена в поле объявления: {fp / 1e6:g} млн (в тексте не найдена — проверьте)"
    iid = re.search(r"/item/(\d+)", item["h"])
    return {
        "id": f"mp:{iid.group(1) if iid else item['h']}",
        "source": "Marketplace",
        "url": item["h"],
        "title": title[:140],
        "price": price,
        "_field": from_field,  # цены в заголовке нет — открыть описание
        "district": district(title) or place,
        "area_m2": None,
        "image": item["img"],
        "text": f"{title}\n{place}{note}",
        "posted_at": None,  # Marketplace не показывает дату в списке; сортировка «новые» — берём время, когда увидели
    }


def fetch(cfg, on_batch=None):
    """on_batch(ads) — после каждой страницы (раздел/запрос): run.py сразу сохраняет."""
    global _HOUSES, _BIG
    _HOUSES = bool(cfg.get("houses"))
    _BIG = bool(cfg.get("big_ok"))  # профиль «большое»: склады/помещения не мусор
    from playwright.sync_api import sync_playwright

    out, seen = [], set()
    with sync_playwright() as pw:
        ctx = open_browser(pw, "fb_profile", headless=cfg.get("fb_headless", False))
        if not has_cookie(ctx, "https://www.facebook.com", "c_user"):
            print("  [marketplace] нет входа в Facebook — пропускаю")
            ctx.close()
            return []
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        urls = _urls(cfg)
        cache = _load_cache()
        budget = {"left": cfg.get("mp_details", 40), "opened": 0}
        for n, url in enumerate(urls, 1):
            t0 = time.time()
            items = {}
            try:
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_selector('a[href*="/marketplace/item/"]', timeout=15000)
                for _ in range(cfg.get("mp_scrolls", 4)):
                    for it in page.evaluate(_ITEMS):
                        items[it["h"]] = it
                    page.mouse.wheel(0, 3000)
                    page.wait_for_timeout(random.randint(1200, 2000))
                for it in page.evaluate(_ITEMS):
                    items[it["h"]] = it
            except Exception as e:
                print(f"  [marketplace] {n}/{len(urls)}: ошибка {str(e)[:80]}")
            ads = [a for a in (_to_ad(it, search=n > 1) for it in items.values()) if a and a["id"] not in seen]
            seen.update(a["id"] for a in ads)
            # цены нет в карточке — открыть объявление и поискать цену/дату в описании (с кэшем, в пределах лимита).
            # Открываем сразу в нескольких вкладках (от пользователя 24.11: «сделай открытие параллельным»)
            need = [a for a in ads if (a["price"] is None or a.get("_field")) and not _cached(cache, a["id"])]
            need = need[:max(0, budget["left"])]
            if need:
                texts = _open_many(ctx, [a["url"] for a in need], cfg.get("parallel_tabs", 4))
                for a in need:
                    if texts.get(a["url"]):
                        cache[a["id"]] = _info(texts[a["url"]], a)
                budget["left"] -= len(need)
                budget["opened"] += len(need)
            ads = [a for a in (_with_details(page, a, cache, budget) for a in ads) if a]
            if on_batch and ads:
                on_batch(ads)
            out += ads
            label = "аренда" if n == 1 else urllib.parse.unquote(url.split("query=")[1].split("&")[0])
            print(f"  [marketplace] {n}/{len(urls)} {label}: карточек {len(items)}, новых для прохода {len(ads)}, "
                  f"{round(time.time() - t0)} с")
            time.sleep(random.uniform(1, 2.5))
        _save_cache(cache)
        if budget["opened"]:
            print(f"  [marketplace] открыто объявлений ради цены/даты: {budget['opened']}")
        ctx.close()
    return out


# ---- подробности объявления: цена и дата из описания. Кэш, чтобы не открывать одно и то же каждый проход.
def _cache_file():
    from core import cities
    return ROOT / "data" / f"mp_details_{cities.CURRENT['key']}.json"


def _load_cache():
    try:
        return json.loads(_cache_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_cache(cache):
    try:
        _cache_file().parent.mkdir(exist_ok=True)
        _cache_file().write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


_POSTED = re.compile(r"(\d+)\s*(минут|час|дн|день|дня|недел|phút|giờ|ngày|tuần|minute|hour|day|week)", re.I)
_UNIT = {"мин": 60, "час": 3600, "дн": 86400, "ден": 86400, "дня": 86400, "нед": 604800, "phú": 60, "giờ": 3600,
         "ngà": 86400, "tuầ": 604800, "min": 60, "hou": 3600, "day": 86400, "wee": 604800}


def _posted_at(text):
    """«Опубликовано 3 часа назад» / «Đã niêm yết 2 ngày trước» / «Listed 5 hours ago» -> unix."""
    for line in text.split("\n"):
        low = line.lower()
        if not any(w in low for w in ("опубликовано", "niêm yết", "listed", "đăng")):
            continue
        if any(w in low for w in ("вчера", "hôm qua", "yesterday")):
            return time.time() - 86400
        m = _POSTED.search(low)
        if m:
            return time.time() - int(m.group(1)) * _UNIT.get(m.group(2).lower()[:3], 3600)
    return None


_DESC = re.compile(r"\n(?:Описание|Mô tả|Mo ta|Description|Chi tiết)\n")
# карточка «товара» (не раздел «Недвижимость»): заголовка «Описание» нет, текст идёт после «Состояние\n<значение>\n»
_STATE = re.compile(r"\n(?:Состояние|Tình trạng|Condition)\n[^\n]*\n")
# после описания — продавец и чужие объявления со своими ценами: отрезать
_TAIL = re.compile(r"\n(?:Информация о продавце|Сведения о продавце|Seller information|Thông tin về người bán|"
                   r"Похожие|Today's picks|Gợi ý hôm nay|Подробнее о продавце)\b")
# служебные строки карточки: поле цены «12 ₫», «· В наличии», «Размещено здесь: …», кнопки
_SERVICE = re.compile(r"^\s*(?:[\d\s .,]*₫.*|·.*|Размещено здесь:.*|Listed in.*|Отправить сообщение|Подробнее|"
                      r"Send seller a message|Message|Сохранить|Поделиться)\s*$")


def _desc(text):
    """Текст объявления, написанный хозяином, — без поля цены (оно часто врёт), продавца и чужих объявлений."""
    if _DESC.search(text):
        text = _DESC.split(text, 1)[-1]
    elif _STATE.search(text):
        text = _STATE.split(text, 1)[-1]
    text = _TAIL.split(text, 1)[0]
    return "\n".join(l for l in text.split("\n") if not _SERVICE.match(l)).strip()


def _text_price(desc, title):
    """Правило (от пользователя): цена — из описания, иначе из заголовка; поле цены не берём. None → «Непонятное»."""
    return rent_price(desc) or rent_price(title or "")


_HOUSES = False  # выставляет fetch из cfg["houses"]
_BIG = False  # выставляет fetch из cfg["big_ok"]


_MORE = """() => document.querySelectorAll('div[role="main"] div[role="button"], div[role="main"] span[role="button"]')
    .forEach(b => { const t = (b.innerText || '').trim();
      if (t === 'Ещё' || t === 'Xem thêm' || t === 'See more') try { b.click(); } catch (e) {} })"""


def _cached(cache, iid):
    info = cache.get(iid)
    return bool(info and info.get("v") in (3, 4) and info.get("desc"))


def _info(text, ad):
    """Кэш-запись по тексту страницы объявления (цена/дата из описания, мусор)."""
    desc = _desc(text)  # само описание: без поля цены, которое часто врёт
    return {"v": 4, "price": _text_price(desc, ad["title"]), "posted": _posted_at(text),
            "junk": is_junk(text), "junk_h": is_junk(text, houses_ok=True), "place": district(desc), "desc": desc[:1500]}


def _open_many(ctx, urls, k=4):
    """Открыть объявления пачками по k вкладок одновременно: начать загрузку во всех, потом снять текст с каждой.
    -> {url: текст страницы}. Время пачки ≈ самая медленная вкладка, а не сумма."""
    out = {}
    if not urls:
        return out
    tabs = [ctx.new_page() for _ in range(min(k, len(urls)))]
    try:
        for i in range(0, len(urls), len(tabs)):
            batch = list(zip(tabs, urls[i:i + len(tabs)]))
            for pg, u in batch:
                try:
                    pg.goto(u, wait_until="commit", timeout=20000)  # не ждём загрузки — сразу следующую вкладку
                except Exception:
                    pass
            for pg, u in batch:
                try:
                    pg.wait_for_selector('div[role="main"]', timeout=15000)
                    pg.wait_for_timeout(1200)
                    pg.evaluate(_MORE)  # описание свёрнуто под «Ещё» — цена часто там
                    pg.wait_for_timeout(500)
                    out[u] = pg.inner_text('div[role="main"]')[:4000]
                except Exception:
                    pass
            time.sleep(random.uniform(0.5, 1.2))
    finally:
        for t in tabs:
            try:
                t.close()
            except Exception:
                pass
    return out


def _with_details(page, ad, cache, budget):
    """Для объявления без цены: открыть страницу, взять цену и дату из описания. None — если это не аренда жилья."""
    if ad["price"] is not None and not ad.get("_field"):
        return ad  # цена из заголовка — надёжна; из поля — проверить по описанию
    iid = ad["id"]
    info = cache.get(iid)
    if info is not None and info.get("v") == 3 and info.get("desc"):
        # v3: цену брали и из всей страницы (с полем цены) — пересчитать по сохранённому тексту, без открытия
        d = _desc(info["desc"])
        info = dict(info, v=4, desc=d, price=_text_price(d, ad["title"]))
        cache[iid] = info
    if info is not None and info.get("v") != 4:
        info = None  # старый формат кэша — открыть заново
    if info is None:
        if budget["left"] <= 0:
            return ad  # лимит на этот проход исчерпан — разберёт следующий
        budget["left"] -= 1
        budget["opened"] += 1
        try:
            page.goto(ad["url"], wait_until="domcontentloaded")
            page.wait_for_selector('div[role="main"]', timeout=12000)
            page.wait_for_timeout(1500)
            page.evaluate("""() => document.querySelectorAll('div[role="main"] div[role="button"], div[role="main"] span[role="button"]')
                .forEach(b => { const t = (b.innerText || '').trim();
                  if (t === 'Ещё' || t === 'Xem thêm' || t === 'See more') try { b.click(); } catch (e) {} })""")
            page.wait_for_timeout(600)  # описание свёрнуто под «Ещё» — цена часто там
            text = page.inner_text('div[role="main"]')[:4000]
        except Exception:
            return ad
        desc = _desc(text)  # само описание: без поля цены, которое часто врёт
        info = {"v": 4, "price": _text_price(desc, ad["title"]), "posted": _posted_at(text),
                "junk": is_junk(text), "junk_h": is_junk(text, houses_ok=True), "place": district(desc), "desc": desc[:1500]}
        cache[iid] = info
        time.sleep(random.uniform(0.8, 1.6))
    junk = info.get("junk_h", info.get("junk")) if _HOUSES else info.get("junk")  # профиль 2pn: дома не мусор
    if _BIG:
        junk = False  # кэш считал склады мусором — для «большого» проверяем заново
    if junk or is_junk(ad["title"], info.get("desc") or "", houses_ok=_HOUSES, big_ok=_BIG):  # фильтр мог улучшиться после кэша
        return None
    ad = dict(ad)
    ad["price"] = info.get("price")  # только из текста; нет — «Непонятное» (поле цены — в подсказке)
    ad["posted_at"] = info.get("posted") or ad["posted_at"]
    if info.get("place") and ad["district"] in ("", cities.CURRENT["name"], "Nha Trang", "Da Nang", "Đà Nẵng"):
        ad["district"] = info["place"]
    ad["text"] = (ad["text"] + "\n" + (info.get("desc") or ""))[:1500]
    return ad
