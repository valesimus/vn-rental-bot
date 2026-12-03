# Booking.com: самые дешёвые ОТДЕЛЬНЫЕ комнаты/студии города (без коек), цена за ночь (config "booking_nights", 1).
# Не объявления аренды, а цели для переговоров «на месяц напрямую» (без комиссии Booking обычно дешевле).
# Результат — report/build_negotiate.py -> negotiate.html. Опыт 12.11: койка от 3,06 млн, комната от ~5,2 млн / 30 ночей.
import datetime
import re
import time

from core import cities

_DORM = re.compile(r"dorm|bed in|bunk|capsule", re.I)


def _url(city, d1, d2, offset):
    return (f"https://www.booking.com/searchresults.html?ss={city.replace(' ', '+')}&checkin={d1}&checkout={d2}"
            f"&group_adults=1&no_rooms=1&order=price&selected_currency=VND&lang=en-us&offset={offset}")


def fetch(cfg, pages=8):  # первые страницы — койки в дормах, отдельные комнаты дальше
    """[{name, room, km, total, night, score, url}] — отдельные комнаты, по возрастанию цены за ночь."""
    import json, pathlib  # выключено в config.json -> не ходим (перечитываем: бот мог стартовать до выключения)
    if not json.loads((pathlib.Path(__file__).parent.parent / "config.json").read_text(encoding="utf-8"))["sources"].get("booking"):
        raise RuntimeError("booking выключен (от пользователя)")
    from playwright.sync_api import sync_playwright
    d1 =datetime.date.today() + datetime.timedelta(days=3)
    nights = cfg.get("booking_nights", 1)  # цена за ночь ×30 — основа расчёта «цели на месяц» (от пользователя)
    d2 = d1 + datetime.timedelta(days=nights)
    city = cities.CURRENT.get("booking", "Nha Trang")
    out, seen = [], set()
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(channel="chrome", headless=False)  # без окна Booking отдаёт пустой список
        except Exception:
            b = pw.chromium.launch(channel="msedge", headless=False)
        p = b.new_page(locale="en-US")
        for i in range(pages):
            p.goto(_url(city, d1, d2, i * 25), wait_until="domcontentloaded")
            p.wait_for_timeout(7000)
            for c in p.query_selector_all('div[data-testid="property-card"]'):
                t = c.inner_text().replace("\n", " | ")
                name = (c.query_selector('div[data-testid="title"]') or c).inner_text().strip()
                total = (re.findall(r"(?:Total|Price)\s*VND\s*([\d,]+)", t) or [None])[-1]  # 1 ночь: «Price VND 150,000»; скидка — последняя
                if not total or name in seen:
                    continue
                room = re.search(r"\|\s*([^|]*(?:Room|Studio|Apartment|Bungalow|Suite|Bed)[^|]*)\|", t)
                room = room.group(1).strip() if room else ""
                if _DORM.search(room) or "Dormitory" in t or "Bed in dorm" in t:
                    continue
                seen.add(name)
                link = c.query_selector('a[data-testid="title-link"]')
                km = re.search(r"([\d.]+)\s*(km|m) from downtown", t)
                score = re.search(r"Scored ([\d.]+)", t)
                out.append({
                    "name": name, "room": room,
                    "km": (float(km.group(1)) / (1000 if km.group(2) == "m" else 1)) if km else None,
                    "total": int(total.replace(",", "")),
                    "night": int(total.replace(",", "")) // nights,
                    "score": float(score.group(1)) if score else None,
                    "url": (link.get_attribute("href") or "").split("?")[0] if link else "",
                })
            time.sleep(2)
        b.close()
    out.sort(key=lambda r: r["night"])
    print(f"  [booking] отдельных комнат: {len(out)}, дешевле всего {out[0]['night']:,} за ночь" if out else "  [booking] пусто")
    return out
