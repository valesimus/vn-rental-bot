# batdongsan.com.vn — крупнейший сайт недвижимости (совет друга пользователя 24.11). Без браузера отдаёт 403,
# поэтому открываем через Chrome со своим профилем bds_profile/. Комнаты, квартиры, дома Нячанга; карточка списка:
# заголовок, «7,5 triệu/tháng», площадь, район, «Đăng 2 ngày trước».
import re
import time

from core.district import district
from core.price import rent_price
from sources.browser import open_browser

_CATS = ["cho-thue-nha-tro-phong-tro-nha-trang-kh", "cho-thue-can-ho-chung-cu-nha-trang-kh", "cho-thue-nha-rieng-nha-trang-kh"]
_CARDS = """() => Array.from(document.querySelectorAll('.js__card')).map(e => ({
  h: (e.querySelector('a') || {}).href || '', t: e.innerText || '',
  img: ((e.querySelector('img') || {}).src || '')}))"""
_AGE = {"phút": 60, "giờ": 3600, "ngày": 86400, "tuần": 604800, "tháng": 2592000}


def _posted(t):
    low = t.lower()
    if "hôm nay" in low:
        return time.time() - 6 * 3600
    if "hôm qua" in low:
        return time.time() - 86400
    m = re.search(r"đăng\s*(\d+)\s*(phút|giờ|ngày|tuần|tháng)\s*trước", low)
    if m:
        return time.time() - int(m.group(1)) * _AGE[m.group(2)]
    # старше недели карточка пишет дату: «Đăng 24/10/2026» (от пользователя 25.11: месячное шло как свежее)
    m = re.search(r"đăng\s*(\d{1,2})/(\d{1,2})/(\d{4})", low)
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
        ctx = open_browser(pw, "bds_profile", headless=False)  # headless сайт режет
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for cat in _CATS:
            for p in range(1, cfg.get("bds_pages", 3) + 1):
                url = f"https://batdongsan.com.vn/{cat}" + (f"/p{p}" if p > 1 else "")  # ?sortValue=… вызывает проверку Cloudflare
                try:
                    page.goto(url, wait_until="domcontentloaded")
                    page.wait_for_selector(".js__card", timeout=15000)
                    page.wait_for_timeout(1500)
                    cards = page.evaluate(_CARDS)
                except Exception as e:
                    print(f"  [batdongsan] {cat} стр.{p}: ошибка {str(e)[:60]}")
                    break
                old = 0
                for c in cards:
                    m = re.search(r"-pr(\d+)", c["h"])
                    if not m or m.group(1) in seen:
                        continue
                    seen.add(m.group(1))
                    lines = [l.strip() for l in c["t"].split("\n") if l.strip() and l.strip() != "·"]
                    title = next((l for l in lines if len(l) > 25), lines[0] if lines else "")
                    posted = _posted(c["t"])
                    if not posted or time.time() - posted > max_age:
                        old += 1  # дата не прочитана — свежесть не доказана, не берём
                        continue
                    out.append({
                        "id": f"bds:{m.group(1)}", "source": "Batdongsan", "url": c["h"].split("?")[0],
                        "title": title[:140], "price": rent_price(c["t"]),
                        "district": district(next((l for l in lines if l.startswith("P. ")), "")) or district(title),
                        "area_m2": int(float(a.group(1).replace(",", "."))) if (a := re.search(r"([\d.,]+)\s*m²", c["t"])) else None,
                        "image": c["img"] or None, "text": " · ".join(lines)[:1500], "posted_at": posted,
                    })
                if cards and old == len(cards):
                    break  # вся страница старше срока — дальше только старее
                time.sleep(4)  # чаще — Cloudflare показывает проверку
        ctx.close()
    print(f"  [batdongsan] карточек {len(out)}")
    return out
