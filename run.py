# Точка входа: 1) вход в Facebook (если нужно — ждёт, пока человек войдёт) 2) опрос источников ->
# фильтр по цене -> база -> listings.html (с подборкой «дёшево и близко к центру»). Город — config.json "city".
# python run.py             — один проход
# python run.py --login     — только вход в Facebook
# python run.py --loop 30   — повторять каждые 30 минут
# python run.py --no-fb     — без Facebook и Marketplace (быстро)
import argparse
import importlib
import json
import re
import sys
import time
import webbrowser
from pathlib import Path

from core import cities, dedupe, profile, store
from core.district import plain
from core.filters import is_big, is_daily, is_elsewhere, is_junk, is_outside, unclear_ok
from core.price import short_price, text_price
from report.build_html import build

ROOT = Path(__file__).resolve().parent
FB_SOURCES = ("facebook", "fb_search", "marketplace")  # нужен вход в Facebook; сохраняют по ходу (on_batch)


# посуточная аренда (отели, апартаменты на ночь) — не нужна
_DAILY = re.compile(r"thuê ngày|theo ngày|/ ?ngày|/ ?đêm|qua đêm|по суткам|посуточно|per night|/night", re.I)


def keep(ad, cfg):
    daily = cfg.get("daily_ok", False)  # профиль «краткий срок»: посуточное нужно
    if ((not daily and _DAILY.search(f"{ad.get('title', '')} {ad.get('text', '')}"))
            or is_junk(ad.get("title"), ad.get("text"), houses_ok=cfg.get("houses", False), big_ok=cfg.get("big_ok", False), daily_ok=daily)
            or (not cfg.get("outside_ok") and is_outside(ad.get("title"), ad.get("district"), ad.get("text")))
            or is_elsewhere(ad.get("title"), ad.get("district"), ad.get("text"))):  # склады — на окраинах
        return False  # посуточно, бизнес, продажа, «ищу», пригороды (core/filters.py)
    if daily and not is_daily(ad.get("title"), ad.get("text")):
        return False  # «краткий срок» — только посуточно / по неделям, обычная аренда идёт в другие страницы
    if cfg.get("min_m2") and not is_big(ad, cfg["min_m2"]):
        return False  # профиль «большое»: склад/ангар/цех или площадь от min_m2
    if cfg.get("require") and not re.search(cfg["require"], plain(f"{ad.get('title', '')} {ad.get('text', '')}")):
        return False  # профиль «студии»: в тексте должно быть studio / căn hộ mini / 1PN / khép kín (config "require")
    txt = plain(f"{ad.get('title', '')} {ad.get('text', '')}")
    if cfg.get("exclude") and re.search(cfg["exclude"], txt):
        return False  # профиль ru1: комнаты в общем доме, подселение
    if cfg.get("types"):  # приложение: типы жилья из окна настройки (core/kinds.py), тип не понять — не берём
        from core.kinds import detect
        if detect(ad) not in cfg["types"]:
            return False
    if cfg.get("photo_required") and not ad.get("image"):
        return False  # без фото не нужно (от пользователя 03.12)
    if cfg.get("rooms_max") is not None:  # ru1: студия / 1 спальня (от пользователя 03.12)
        n = profile.rooms(ad)
        if n is not None and n > cfg["rooms_max"]:
            return False
    if cfg.get("areas"):  # ru1: только центр и север; район не понять — не берём
        from core.district import district_key
        if district_key(f"{ad.get('district') or ''} {ad.get('title', '')} {ad.get('text', '')}") not in cfg["areas"]:
            return False
    if cfg.get("rooms"):  # профиль «2 спальни»: число спален из поля сайта или из текста; не понять — не берём
        n = profile.rooms(ad)
        if n is None or not (cfg["rooms"][0] <= n <= cfg["rooms"][1]):
            return False
    tp = (short_price if daily else text_price)(ad.get("title"), ad.get("text"))  # цена из описания главнее поля (от пользователя)
    if tp:
        ad["price"] = tp
    p = ad.get("price")
    if cfg.get("strict_price"):  # ru1: только понятная цена (core/price_sure.py), «Непонятного» нет
        from core.price_sure import sure
        return p is not None and cfg["min_price"] <= p <= cfg["max_price"] and sure(ad.get("title"), ad.get("text"), p, cfg["max_price"])
    if p is None:
        # цены в описании нет: в «Непонятное» — только FB и Marketplace (у MP — если поле цены в бюджете), от пользователя 24.11
        m = re.search(r"Цена в поле объявления:\s*([\d.]+)\s*млн", ad.get("text") or "")
        if m:
            return cfg["min_price"] <= float(m.group(1)) * 1e6 <= cfg["max_price"] and unclear_ok(ad.get("title"), ad.get("text"))
        return ad["source"] in ("Facebook", "Marketplace") and unclear_ok(ad.get("title"), ad.get("text"))
    return cfg["min_price"] <= p <= cfg["max_price"]


def merged(cfg, names):
    """Один общий проход для всех поисков (от пользователя 24.11: «собери всё в одну, чтобы не было лишних проходок»):
    источники — объединение профилей, цены — от самой низкой до самой высокой; раскладка по страницам — run.keep."""
    pcs = {n: profile.apply(cfg, n) for n in names}
    profile.apply(cfg, "")
    allp = list(pcs.values())
    m = dict(cfg)
    m["min_price"] = min(p["min_price"] for p in allp)
    m["max_price"] = max(p["max_price"] for p in allp)
    m["max_age_days"] = max(p["max_age_days"] for p in allp)
    m["houses"], m["big_ok"] = True, any(p.get("big_ok") for p in allp)  # мусор режет keep() по каждому профилю
    m["sources"] = {}
    for p in allp:
        for k, v in p["sources"].items():
            m["sources"][k] = m["sources"].get(k, False) or v
    m["chotot_query"] = "cg=1000"
    m["chotot_cats"] = sorted({c for p in allp for c in p.get("chotot_cats", (1010, 1050))})
    for key in ("mp_queries", "fb_search_queries"):
        m[key] = list(dict.fromkeys(q for p in allp for q in p.get(key, [])))
    for key in ("pages_per_site", "muaban_pages"):
        m[key] = max(p.get(key, 0) for p in allp) or cfg.get(key)
    m.pop("mp_min_bedrooms", None)
    return m, pcs


def one_pass(cfg, no_fb=False, fb_ok=True, pcs=None, base=None):
    """cfg — общий (merged); pcs — {профиль: его настройки}: каждая порция объявлений раскладывается по всем страницам."""
    start = time.time()
    pcs = pcs or {"": cfg}
    base = base or cfg
    cons = {}
    for n in pcs:
        profile.apply(base, n)
        cons[n] = store.connect()
    from contacts import book, page as contacts_page, zalo_groups
    ccon = book.connect()  # база контактов: из КАЖДОГО объявления, до фильтра цены (от пользователя)
    # сайты (не Facebook) качаются в фоне одновременно с Facebook — у них свои браузеры; сохраняет только этот поток
    # (от пользователя 24.11: «сделай параллельно, быстрее»)
    from concurrent.futures import ThreadPoolExecutor
    active = [n for n, on in cfg["sources"].items() if on and not (n in FB_SOURCES and (no_fb or not fb_ok))]
    pool = ThreadPoolExecutor(max_workers=4)
    bg = {n: pool.submit(importlib.import_module(f"sources.{n}").fetch, cfg) for n in active if n not in FB_SOURCES}
    order = [n for n in active if n in FB_SOURCES] + [n for n in active if n not in FB_SOURCES]
    for name in order:
        print(f"[{time.strftime('%H:%M')}] {name}..." + ("" if name in FB_SOURCES else " (скачано в фоне)"), flush=True)
        stat = {"found": 0, "good": 0, "new": 0}

        def save_now(ads):
            """Сохранить порцию сразу во все страницы (после группы / страницы Marketplace)."""
            try:
                stat["contacts"] = stat.get("contacts", 0) + book.add(ccon, ads)
                zalo_groups.add(ads)  # ссылки на Zalo-группы из постов (contacts/zalo_groups.py)
            except Exception as e:
                print(f"  контакты: ошибка {e}")
            stat["found"] += len(ads)
            for n, pc in pcs.items():
                profile.apply(base, n)
                cand = [dict(a) for a in ads]
                good = [a for a in cand if keep(a, pc)]
                stat["good"] += len(good)
                fresh_new = []
                stat["new"] += store.save(cons[n], good, fresh_new)
                try:
                    from notify import telegram
                    telegram.ads(fresh_new, n)  # новое — сразу в Telegram (от пользователя 26.11)
                except Exception as e:
                    print(f"  [telegram] ошибка {str(e)[:60]}")
                ids = {a["id"] for a in good}
                store.drop(cons[n], [a["id"] for a in ads if a["id"] not in ids])
                build(dedupe.unique(store.recent(cons[n], pc["max_age_days"])), pc, start)  # без повторов (03.12)

        mod = importlib.import_module(f"sources.{name}")
        if name == "booking":  # не объявления, а страница negotiate.html «договориться на месяц»
            try:
                from report.build_negotiate import build as build_neg
                build_neg(bg[name].result(), cfg)
            except Exception as e:
                print(f"  ошибка: {e}")
            continue
        try:
            if name in FB_SOURCES:
                mod.fetch(cfg, on_batch=save_now)  # сохраняет по ходу — сбой не стирает собранное
            else:
                save_now(bg[name].result())
        except Exception as e:
            print(f"  ошибка: {e}")
        print(f"  найдено {stat['found']}, подошло (по всем страницам) {stat['good']}, новых {stat['new']}, новых контактов {stat.get('contacts', 0)}")
    pool.shutdown(wait=False)
    for n, pc in pcs.items():
        profile.apply(base, n)
        rows = store.recent(cons[n], pc["max_age_days"])
        path = build(dedupe.unique(rows), pc, start)  # одна квартира из 10 групп — одна карточка (от пользователя 03.12)
        if pc.get("site") or pc.get("telegram_link_to"):  # свой сайт (ru1, приложение): Netlify и ссылка — если настроены
            try:
                from notify import netlify
                from report import build_ru1
                build_ru1.build(rows, pc)
                netlify.send_link_once(netlify.deploy(), pc["telegram_link_to"])
            except Exception as e:
                print(f"  [ru1] ошибка {str(e)[:80]}")
        cons[n].close()
    profile.apply(base, "")
    contacts_page.build(ccon)
    try:
        from contacts import stays
        stays.write()  # stays.csv: недорогие отели/гостевые дома — спросить цену за месяц (от пользователя)
    except Exception as e:
        print(f"  stays: ошибка {e}")
    ccon.close()
    print(f"[{time.strftime('%H:%M')}] Готово: {path}")
    return path


class _Tee:
    """Печать и в окно, и в data/run.log (журнал виден, даже если окно закрыто)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            try:
                st.write(s)
                st.flush()
            except Exception:
                pass

    def flush(self):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    (ROOT / "data").mkdir(exist_ok=True)
    log = open(ROOT / "data" / "run.log", "a", encoding="utf-8")
    log.write(f"\n===== запуск {time.strftime('%Y-%m-%d %H:%M')} =====\n")
    sys.stdout = _Tee(sys.__stdout__, log)
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=int, default=0, help="повторять каждые N минут")
    ap.add_argument("--no-fb", action="store_true", help="без Facebook и Marketplace (быстро)")
    ap.add_argument("--open", action="store_true", help="открыть страницу в браузере")
    ap.add_argument("--login", action="store_true", help="только войти в Facebook и выйти")
    ap.add_argument("--profile", default="", help="профиль из config.json \"profiles\" (напр. 2pn) — только он")
    ap.add_argument("--deep", action="store_true", help="глубокий проход: все группы, листать глубже (история за ~5 дней)")
    a = ap.parse_args()
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if a.deep:  # один раз набрать историю: ~60 постов на группу, все группы, Marketplace глубже; страница — за 5 дней
        cfg.update(fb_scrolls_per_group=20, fb_groups_per_pass=10_000, mp_scrolls=10, pages_per_site=4,
                   max_age_days=max(cfg["max_age_days"], 5))
        print("Режим: ГЛУБОКИЙ проход")
    city = cities.use(cfg["city"])
    print(f"Город: {city['name']}")
    fb_ok = False
    if not a.no_fb:
        from sources.login import ensure_login
        fb_ok = ensure_login(cfg)  # 1) вход в Facebook
        if a.login:
            return
    print("Ищу объявления везде...")
    def all_passes():
        """Основной поиск + профили из config \"loop_profiles\" (свои база и страница, core/profile.py)."""
        names = [a.profile] if a.profile else cfg.get("loop_profiles", []) + [""]
        if a.profile:
            pc = profile.apply(cfg, a.profile)
            return one_pass(pc, a.no_fb, fb_ok, {a.profile: pc}, cfg)
        mc, pcs = merged(cfg, names)
        print(f"--- один общий проход: {', '.join(n or 'основной' for n in names)} ---")
        out = one_pass(mc, a.no_fb, fb_ok, pcs, cfg)
        profile.apply(cfg, "")
        if fb_ok and not a.no_fb:  # просьбы «помогите найти 2–3 млн с окном» под объявлениями (config outreach.comments_auto)
            print(f"[{time.strftime('%H:%M')}] комментарии-просьбы...")
            try:
                import importlib
                from outreach import comment_auto
                importlib.reload(comment_auto)  # правки модуля — без перезапуска (25.11 старый код висел в памяти всю ночь)
                comment_auto.run(cfg)
            except Exception as e:
                print(f"  [комментарии-просьбы] ошибка {str(e)[:80]}")
        return out
    path = all_passes()  # 2) поиск
    if a.open:
        site = ROOT / cfg.get("site_dir", "") / "index.html"  # приложение: открыть свой сайт-подборку
        webbrowser.open((site if cfg.get("site_dir") and site.exists() else path).as_uri())
    while a.loop:
        print(f"Следующий проход через {a.loop} мин. (Ctrl+C — стоп)")
        time.sleep(a.loop * 60)
        all_passes()


if __name__ == "__main__":
    main()
