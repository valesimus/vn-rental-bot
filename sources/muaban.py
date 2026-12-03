# Muaban.net: открытый API объявлений, вся аренда города (category 33 «BĐS», subcategory 46 «Cho thuê»),
# фильтр цены на стороне API, свежие первыми, есть дата публикации. Коды города — core/cities.py ("muaban").
from datetime import datetime

from core import cities
from core.http import get_json

API = ("https://muaban.net/listing/v1/classifieds/listing?category_id=33&subcategory_id=46"
       "&city_id={c}&district_id={d}&price={lo}-{hi}&limit=20&offset={o}")


def _ts(s):
    try:
        return datetime.fromisoformat(s).timestamp()
    except (TypeError, ValueError):
        return None


def fetch(cfg):
    city_id, district_id = cities.CURRENT["muaban"]
    out = []
    for page in range(cfg.get("muaban_pages", cfg.get("pages_per_site", 2))):  # профиль 2pn листает глубже: спальни фильтруем сами
        items = get_json(API.format(c=city_id, d=district_id, lo=cfg["min_price"], hi=cfg["max_price"], o=page * 20)).get("items") or []
        for a in items:
            out.append({
                "id": f"muaban:{a['id']}",
                "source": "Muaban",
                "url": "https://muaban.net" + a.get("url", ""),
                "title": a.get("title", ""),
                "price": a.get("price") or None,
                "district": a.get("location", ""),
                "area_m2": None,
                "image": (a.get("covers") or [None])[0],
                "text": a.get("summary", ""),
                "posted_at": _ts(a.get("publish_at")),
                "rooms": next((int(x["value"].split()[0]) for x in a.get("attributes") or []
                               if str(x.get("value", "")).endswith(" PN") and x["value"].split()[0].isdigit()), None),
            })
        if len(items) < 20:
            break
    return out
