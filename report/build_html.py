# Собирает listings.html: подборка «дёшево и близко к центру», карточки, фильтры, сортировка. Работает без интернета.
# Оценка для подборки: цена + km_cost за каждый км до центра (config.json), меньше — лучше.
import hashlib
import html
import json
import re
from pathlib import Path

from core import cities
from core.filters import area, is_daily, is_elsewhere, is_junk, is_outside, is_roommate, phone, unclear_ok
from core.profile import rooms
from core.terms import available, deposit  # залог и «свободно с» на карточке (совет друга, 24.11)
from sources.fb_search import _here  # поиск FB — только посты про свой город
from core.price import short_price, text_price
from core.geo import point, to_center
from core.utilities import extras

OUT = Path(__file__).resolve().parent.parent / "listings.html"
TEMPLATE = Path(__file__).resolve().parent / "template.html"


def _nav(cfg):
    """Кнопки-переключатель между поисками: основной (комнаты) и профили (config "profiles") — у каждого своя страница."""
    from core import profile
    items = [("", cfg.get("base_button") or "Комнаты до " + f"{cfg.get('base_max', 3_000_000) / 1e6:g} млн")]
    items += [(k, v.get("button") or v.get("label", k).strip("· ")) for k, v in cfg.get("profiles", {}).items() if not v.get("hidden")]
    if len(items) < 2:
        return ""
    links = "".join(f'<a href="listings{"_" + k if k else ""}.html"{" class=on" if k == profile.NAME else ""}>{html.escape(t)}</a>'
                    for k, t in items)
    if cfg.get("sources", {}).get("booking") or Path(OUT.with_name("negotiate.html")).exists():
        links += '<a href="negotiate.html">Отели: цена за месяц</a>'  # sources/booking.py → report/build_negotiate.py
    return f'<nav class="kinds">{links}</nav>'


def build(ads, cfg, run_start):
    rows, seen = [], set()
    for a in ads:
        a = dict(a)
        daily = cfg.get("daily_ok", False)  # профиль «краткий срок»: ночь ×30 ×75% (core/price.short_price)
        tp = (short_price if daily else text_price)(a["title"], a["text"])  # цена из описания (от пользователя)
        # FB и Marketplace — только из текста (старая цена в базе могла быть прочитана неверно); сайты — поле, если в тексте нет
        a["price"] = tp if a["source"] in ("Facebook", "Marketplace") else (tp or a["price"])
        if a["price"] is not None and not (cfg["min_price"] <= a["price"] <= cfg["max_price"]):
            continue
        fm = a["price"] is None and re.search(r"Цена в поле объявления:\s*([\d.]+)\s*млн", a["text"] or "")
        if fm and not (cfg["min_price"] <= float(fm.group(1)) * 1e6 <= cfg["max_price"]):
            continue  # Marketplace: в описании цены нет, поле — не в бюджете (в «Непонятное» только подходящие)
        body = (a["text"] or "").split("] ", 1)[-1] if (a["text"] or "").startswith("[") else a["text"]
        if is_junk(a["title"], body, houses_ok=cfg.get("houses", False), big_ok=cfg.get("big_ok", False), daily_ok=daily) or (not cfg.get("outside_ok") and is_outside(a["title"], a["district"], body)) or is_elsewhere(a["title"], a["district"], body) or ((a["text"] or "").startswith("[поиск FB") and not _here(a)):
            continue  # бизнес-помещения, продажа, посуточно, «ищу» — даже если уже в базе
        if (daily and not is_daily(a["title"], a["text"])) or (a["price"] is None and not unclear_ok(a["title"], a["text"])):
            continue  # «краткий срок» — только посуточное; «Непонятное» — только явная аренда, не обрезанная на «…»
        # повторы: одно объявление в 5–10 группах и на Marketplace. Склеиваем, если совпало хоть что-то:
        # телефон + цена, заголовок + цена, начало текста. Первым идёт самое свежее — его и показываем.
        norm = lambda t: re.sub(r"\W+", "", (t or "").lower())
        keys = {("t", norm(a["title"])[:40], a["price"]), ("b", norm(body)[:80])}
        tel = phone(f"{a['title']} {body}")
        if tel:
            keys.add(("p", tel, a["price"]))
        if len(norm(a["title"])) < 12:
            keys.discard(("t", norm(a["title"])[:40], a["price"]))  # «Cho thuê», «Căn hộ» — слишком общие заголовки
        if len(norm(body)) < 30:
            keys.discard(("b", norm(body)[:80]))
        if keys & seen:
            continue
        seen |= keys
        k, exact = to_center(a.get("lat"), a.get("lng"), a["district"], a["title"], a["text"])
        la, ln, _ = point(a.get("lat"), a.get("lng"), a["district"], a["title"], a["text"])
        if la is not None and not exact:  # примерная точка: разнести объявления одного места на ~300 м
            h = hashlib.md5(a["id"].encode()).digest()
            la, ln = la + (h[0] - 128) / 128 * 0.003, ln + (h[1] - 128) / 128 * 0.003
        rows.append({
            "id": a["id"], "s": a["source"], "u": a["url"], "t": a["title"], "p": a["price"], "d": a["district"] or "",
            "m": a["area_m2"] or area(f"{a['title']} {body}"), "r": rooms({**a, "text": body}), "i": a["image"], "x": (a["text"] or "")[:400],
            "ts": a["posted_at"] or a["first_seen"], "new": a["first_seen"] >= run_start - 1,
            "k": k, "ke": exact, "la": la, "ln": ln, "og": is_roommate(a["title"], body), "dep": deposit(body), "av": available(body),  # ищут соседа — «Интересное»
            **dict(zip(("e", "en", "eg"), extras(f"{a['title']} {body}"))),  # коммуналка: ₫/мес, пометка, оценка
        })
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8")
    for key, val in {"__DATA__": data, "__MAX__": cfg["max_price"], "__DAYS__": html.escape(str(cfg["max_age_days"])),
                     "__CITY__": html.escape(cities.CURRENT["name"]), "__CENTER__": html.escape(cities.CURRENT["center_name"]),
                     "__KMCOST__": cfg.get("km_cost", 100000), "__LABEL__": html.escape(cfg.get("label", "")), "__NAV__": _nav(cfg),
                     "__T1__": cfg.get("tiers", [1500000, 2500000])[0], "__T2__": cfg.get("tiers", [1500000, 2500000])[1],
                     "__MIN__": cfg["min_price"],
                     "__PLACES__": json.dumps({k.title(): v for k, v in sorted(cities.CURRENT["places"].items())}, ensure_ascii=False),
                     "__CLAT__": cities.CURRENT["center"][0], "__CLNG__": cities.CURRENT["center"][1], "__TOPN__": cfg.get("top_n", 12), "__MAXKM__": cfg.get("max_km", 30)}.items():
        page = page.replace(key, str(val))
    from core import profile
    out = OUT.with_name(f"listings{profile.suffix()}.html")  # у профиля своя страница
    out.write_text(page, encoding="utf-8")
    return out
