# Общий «коннектор» к сайтам объявлений (от пользователя 24.11: «подключи все сайты»). Каждый сайт — адрес списка +
# CSS карточки (подсмотрено в открытых парсерах на GitHub и в самих страницах). Из карточки берём текст, ссылку, фото;
# цену, площадь, район, дату разбирают общие функции (core/price, core/district). Браузер — Chrome без профиля, headless.
# Добавить сайт: строка в SITES. batdongsan (нужен видимый Chrome) и guland — отдельные файлы.
import re
import time

from core.district import district
from core.price import rent_price

SITES = {
    "Thuviennhadat": {"urls": ["https://thuviennhadat.vn/cho-thue-nha-tro-phong-tro-thanh-pho-nha-trang?page={p}",
                               "https://thuviennhadat.vn/cho-thue-nha-dat-thanh-pho-nha-trang?page={p}"],
                      "card": "div.navigateTo"},
    "Phongtro123": {"urls": ["https://phongtro123.com/tinh-thanh/khanh-hoa/thanh-pho-nha-trang?page={p}"],
                    "card": "li.d-flex.bg-white"},
}
_CARDS = """(s) => Array.from(document.querySelectorAll(s)).map(e => ({t: e.innerText || '',
  h: (e.querySelector('a[href*=".html"]') || e.querySelector('a[href]') || {}).href || '',
  img: (e.querySelector('img[src^="http"]') || {}).src || ''}))"""
_AGO = {"phút": 60, "giờ": 3600, "ngày": 86400, "tuần": 604800, "tháng": 2592000}


def _posted(t):
    low = t.lower()
    if "hôm nay" in low:
        return time.time() - 6 * 3600
    if "hôm qua" in low:
        return time.time() - 86400
    m = re.search(r"(\d+)\s*(phút|giờ|ngày|tuần|tháng)\s*trước", low)
    if m:
        return time.time() - int(m.group(1)) * _AGO[m.group(2)]
    m = re.search(r"(\d{1,2})/(\d{1,2})/(20\d\d)", t)
    if m:
        try:
            return time.mktime((int(m.group(3)), int(m.group(2)), int(m.group(1)), 12, 0, 0, 0, 0, -1))
        except (OverflowError, ValueError):
            return None
    return None


def fetch(cfg):
    from playwright.sync_api import sync_playwright
    out, seen = [], set()
    max_age = cfg.get("max_age_days", 2) * 86400
    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch(channel="chrome", headless=True)
        except Exception:
            br = pw.chromium.launch(headless=True)
        page = br.new_page(locale="vi-VN")
        for name, site in SITES.items():
            n0 = len(out)
            for base in site["urls"]:
                for p in range(1, cfg.get("sites_pages", 3) + 1):
                    try:
                        page.goto(base.format(p=p), wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(2000)
                        cards = page.evaluate(_CARDS, site["card"])
                    except Exception as e:
                        print(f"  [{name}] стр.{p}: ошибка {str(e)[:60]}")
                        break
                    old = 0
                    for c in cards:
                        host = re.search(r"//([^/]+)", base).group(1)
                        if not c["h"] or host not in c["h"] or c["h"] in seen:
                            continue  # реклама (adx.admicro…) и повторы
                        seen.add(c["h"])
                        lines = [l.strip() for l in c["t"].split("\n") if len(l.strip()) > 1]
                        title = next((l for l in lines if len(l) > 25), lines[0] if lines else c["h"])
                        posted = _posted(c["t"])
                        if posted and time.time() - posted > max_age:
                            old += 1
                            continue  # старше срока — не берём
                        out.append({
                            "id": f"{name.lower()}:{re.sub(r'[^0-9a-z]+', '', c['h'].lower())[-40:]}",
                            "source": name, "url": c["h"], "title": title[:140], "price": rent_price(c["t"]),
                            "district": district(c["t"]),
                            "area_m2": int(a.group(1)) if (a := re.search(r"(\d{2,5})\s*m(?:²|2)", c["t"])) else None,
                            "image": c["img"] or None, "text": " · ".join(lines)[:1500], "posted_at": posted,
                        })
                    if not cards or old == len(cards):
                        break  # пусто или вся страница старая
                    time.sleep(1)
            print(f"  [{name}] свежих карточек {len(out) - n0}")
        br.close()
    return out
