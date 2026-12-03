# Перепроверка цен Marketplace в базах (основной и профили): цена только из текста объявления (описание, заголовок),
# поле цены — не берём (от пользователя). Нет цены в тексте → цена пустая → раздел «Непонятное» (с подсказкой из поля).
# Неоткрытые объявления открывает в браузере (профиль fb_profile должен быть свободен: бот остановлен).
# Запуск: python -m sources.mp_recheck [--no-browser]
import json
import sys
import time
from pathlib import Path

from core import cities, profile, store
from report.build_html import build
from sources import marketplace as mp

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    cities.use(cfg["city"])
    cache = mp._load_cache()
    names = [""] + list(cfg.get("profiles", {}))
    rows = {}
    for n in names:
        profile.apply(cfg, n)
        con = store.connect()
        rows[n] = con.execute("SELECT id, url, title, text, price FROM ads WHERE source='Marketplace'").fetchall()
        con.close()
    todo = {r[0]: r for rs in rows.values() for r in rs}
    print(f"объявлений Marketplace в базах: {len(todo)}")
    page = ctx = pw = None
    if "--no-browser" not in sys.argv:
        from playwright.sync_api import sync_playwright
        from sources.browser import open_browser
        pw = sync_playwright().start()
        ctx = open_browser(pw, headless=cfg.get("fb_headless", False))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
    budget = {"left": 10_000 if page else 0, "opened": 0}
    result = {}  # id -> (price | None, junk, info)
    for i, (iid, url, title, text, price) in enumerate(todo.values(), 1):
        ad = {"id": iid, "url": url, "title": title, "text": text or "", "price": None, "_field": True,
              "district": "", "posted_at": None}
        for houses in (False, True):  # мусор считаем отдельно для основного поиска и для профиля «с домами»
            mp._HOUSES = houses
            got = mp._with_details(page, ad, cache, budget)
            result[(iid, houses)] = got
        if page and i % 25 == 0:
            mp._save_cache(cache)
            print(f"  {i}/{len(todo)}, открыто {budget['opened']}", flush=True)
    mp._save_cache(cache)
    if ctx:
        ctx.close()
        pw.stop()
    start = time.time()
    for n in names:
        pc = profile.apply(cfg, n)
        con = store.connect()
        ch = gone = unclear = 0
        for iid, url, title, text, old in rows[n]:
            got = result.get((iid, bool(pc.get("houses"))))
            if got is None:
                if (iid, False) in result and cache.get(iid):  # открыли — не аренда жилья
                    con.execute("DELETE FROM ads WHERE id=?", (iid,))
                    gone += 1
                continue
            new = got["price"] if cache.get(iid) else old  # не открыто (ошибка) — оставить как было
            if new is not None and not (pc["min_price"] <= new <= pc["max_price"]):
                con.execute("DELETE FROM ads WHERE id=?", (iid,))
                gone += 1
                continue
            if new != old:
                con.execute("UPDATE ads SET price=?, text=? WHERE id=?", (new, got["text"], iid))
                ch += 1
            unclear += new is None
        con.commit()
        build(store.recent(con, pc["max_age_days"]), pc, start)
        con.close()
        print(f"[{n or 'комнаты'}] цена изменена: {ch}, удалено (дороже/дешевле/не аренда): {gone}, без цены → «Непонятное»: {unclear}")
    profile.apply(cfg, "")
    print(f"открыто в браузере: {budget['opened']}")


if __name__ == "__main__":
    main()
