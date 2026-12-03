# Phongtro123: список "новые" по текущему городу (адрес — core/cities.py). Цена/ссылка/фото — из ld+json карточки, дата — из <time title="..., HH:MM dd/mm/yyyy">.
import json
import re
from datetime import datetime, timedelta, timezone

from core import cities
from core.http import get

VN = timezone(timedelta(hours=7))
LD = '<script type="application/ld+json">'


def _date(s):
    m = re.search(r"(\d{1,2}):(\d{2}) (\d{2})/(\d{2})/(\d{4})", s or "")
    if not m:
        return None
    h, mi, d, mo, y = map(int, m.groups())
    return datetime(y, mo, d, h, mi, tzinfo=VN).timestamp()


def fetch(cfg):
    out = []
    for p in range(1, cfg.get("pages_per_site", 4) + 1):
        html = get(cities.CURRENT["phongtro123"].format(p=p))
        # каждая карточка начинается со своего ld+json — режем страницу по ним
        for li in html.split(LD)[1:]:
            if '"@type":"Hostel"' not in li[:200]:
                continue
            try:
                j = json.loads(li.split("</script>", 1)[0])
            except ValueError:
                continue
            url = j.get("url", "")
            pid = re.search(r"pr(\d+)\.html", url)
            t = re.search(r'<time[^>]*title="([^"]+)"', li)
            area = re.search(r"<span>([\d.,]+) m<sup>", li)
            dist = re.search(r'title="Cho thuê phòng trọ ([^"]+)"', li)
            try:
                price = int(float(j.get("priceRange") or 0)) or None
            except ValueError:
                price = None
            out.append({
                "id": f"pt123:{pid.group(1) if pid else url}",
                "source": "Phongtro123",
                "url": url,
                "title": j.get("name", ""),
                "price": price,
                "district": dist.group(1) if dist else (j.get("address") or {}).get("streetAddress", ""),
                "area_m2": float(area.group(1).replace(",", ".")) if area else None,
                "image": j.get("image"),
                "text": j.get("description", ""),
                "posted_at": _date(t.group(1) if t else None),
            })
    return out
