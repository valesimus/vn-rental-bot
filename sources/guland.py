# guland.vn — сайт объявлений недвижимости (от пользователя 24.11: «ищи местные сайты объявлений»). Аренда в Нячанге:
# комнаты, квартиры, дома. Страница списка отдаёт карточки сразу в HTML: цена «13 triệu / tháng», площадь, время
# («14 giờ trước»), описание. Разбор — по ссылкам guland.vn/post/<slug>-<id>.
import html
import re
import time
import urllib.request

from core.district import district
from core.price import rent_price

_CATS = ["phong-tro", "can-ho-chung-cu", "nha-mat-pho-mat-tien"]
_URL = "https://guland.vn/cho-thue-{cat}-thanh-pho-nha-trang-khanh-hoa?page={p}"
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
_AGE = {"phút": 60, "giờ": 3600, "ngày": 86400, "tuần": 604800, "tháng": 2592000}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "vi"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "ignore")


def _cards(page):
    """[(url, текст карточки)] — от первой ссылки на пост до первой ссылки на следующий пост."""
    marks = [(m.start(), m.group(1)) for m in re.finditer(r'href="(https://guland\.vn/post/[^"]+-(\d+))"', page)]
    out, i = [], 0
    while i < len(marks):
        url = marks[i][1]
        j = i
        while j < len(marks) and marks[j][1] == url:
            j += 1
        end = marks[j][0] if j < len(marks) else marks[i][0] + 6000
        text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page[max(0, marks[i][0] - 400):end])))
        out.append((url, text.strip()))
        i = j
    return out


def fetch(cfg):
    out, seen = [], set()
    for cat in _CATS:
        for p in range(1, cfg.get("guland_pages", 3) + 1):
            try:
                cards = _cards(_get(_URL.format(cat=cat, p=p)))
            except Exception as e:
                print(f"  [guland] {cat} стр.{p}: ошибка {str(e)[:60]}")
                break
            for url, text in cards:
                if url in seen:
                    continue
                seen.add(url)
                m = re.search(r"(\d+)\s*(phút|giờ|ngày|tuần|tháng)\s*trước", text)
                posted = time.time() - int(m.group(1)) * _AGE[m.group(2)] if m else None
                body = re.sub(r"\s*<a\b.*$", "", text.split("Báo cáo tin đăng", 1)[-1]).strip() or text
                head = re.search(r"Chỉ đường\s*(.*?)\s*Mã tin", text)
                price = rent_price(text)
                out.append({
                    "id": f"guland:{url.rsplit('-', 1)[-1]}",
                    "source": "Guland",
                    "url": url,
                    "title": (body[:100] if len(body) > 20 else (head.group(1)[:100] if head else url)),
                    "price": price,
                    "district": district(text),
                    "area_m2": int(float(a.group(1))) if (a := re.search(r"(\d+(?:\.\d+)?)m²", text)) else None,
                    "image": None,
                    "text": f"{head.group(1) if head else ''}\n{body}"[:1500],
                    "posted_at": posted,
                })
            time.sleep(1)
    print(f"  [guland] карточек {len(out)}")
    return out
