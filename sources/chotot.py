# Chotot / Nhatot: открытый API. cg=1000 — вся аренда (phòng trọ, căn hộ, nhà ở), st=u — только «сдаю»
# (st=h — «ищу жильё», не нужно). Регион и город — из core/cities.py. Самые свежие — первыми.
from core import cities
from core.http import get_json

API = "https://gateway.chotot.com/v1/public/ad-listing?{q}&region_v2={r}&limit=50&o={o}&price={lo}-{hi}&st=u"
# профиль может сузить: config "chotot_query" (напр. "cg=1000&rooms=2"), "chotot_cats" (1010 căn hộ, 1020 nhà, 1050 phòng trọ)


def fetch(cfg):
    city = cities.CURRENT
    out = []
    for page in range(cfg.get("pages_per_site", 4)):
        data = get_json(API.format(q=cfg.get("chotot_query", "cg=1000"), r=city["chotot_region"], o=page * 50, lo=cfg["min_price"], hi=cfg["max_price"]))
        ads = data.get("ads") or []
        for a in ads:
            if city["chotot_area"] and city["chotot_area"].lower() not in (a.get("area_name") or "").lower():
                continue  # другой город провинции
            if a.get("category") not in cfg.get("chotot_cats", (1010, 1050)):
                continue  # только căn hộ (1010) и phòng trọ (1050): без домов (1020), офисов (1030), земли (1040)
            out.append({
                "id": f"chotot:{a['list_id']}",
                "source": "Chotot",
                "url": f"https://www.nhatot.com/{a['list_id']}.htm",
                "title": a.get("subject", ""),
                "price": a.get("price"),
                "district": ", ".join(x for x in [a.get("street_name"), a.get("ward_name"), a.get("area_name")] if x),
                "area_m2": a.get("size"),
                "image": a.get("image"),
                "text": (a.get("body") or "")[:600],
                "posted_at": (a.get("list_time") or 0) / 1000 or None,
                "lat": a.get("latitude"),
                "lng": a.get("longitude"),
                "rooms": a.get("rooms"),
                "kind": {1010: "квартира", 1020: "дом", 1050: "комната"}.get(a.get("category")),
            })
        if len(ads) < 50:
            break
    return out
