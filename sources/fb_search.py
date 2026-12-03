# Поиск по ПОСТАМ Facebook (фильтр «свежие») — находит объявления вне наших групп: профили, страницы, другие группы.
# Запросы — config.json "fb_search_queries"; разбор постов общий с sources/facebook.py. Нужен вход в Facebook.
import base64
import json
import random
import time
import urllib.parse

from sources import facebook
from sources.browser import open_browser
from sources.login import has_cookie

# фильтр «Недавние публикации» в поиске Facebook
_RECENT = base64.b64encode(json.dumps(
    {"recent_posts:0": json.dumps({"name": "recent_posts", "args": ""})}).encode()).decode()


def _url(q):
    return ("https://www.facebook.com/search/posts/?q=" + urllib.parse.quote(q)
            + "&filters=" + urllib.parse.quote(_RECENT))


def _here(ad):
    """Пост из поиска — про свой город: в тексте (без пометки бота) есть название города/области или его район;
    и нет другого города (core/filters.is_elsewhere). Иначе — Хошимин/Дананг из поиска по всей стране."""
    from core import cities
    from core.district import district_key, plain
    from core.filters import is_elsewhere
    body = ad["text"].split("] ", 1)[-1] if ad["text"].startswith("[") else ad["text"]
    own = plain(f"{ad['title']} {body}")
    if is_elsewhere(ad["title"], body):
        return False
    words = cities.CURRENT.get("group_must", []) + cities.CURRENT.get("here_words", [])
    return any(w in own for w in words) or bool(district_key(own))


def fetch(cfg, on_batch=None):
    from playwright.sync_api import sync_playwright
    from core import cities
    queries = cities.CURRENT.get("search_queries") or cfg.get("fb_search_queries", [])  # запросы города
    excl = [w.lower() for w in cfg.get("exclude_words", [])]
    out = []
    with sync_playwright() as pw:
        ctx = open_browser(pw, headless=cfg.get("fb_headless", False))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not has_cookie(ctx, "https://www.facebook.com", "c_user"):
            print("  [fb_search] нет входа — пропускаю")
            ctx.close()
            return []
        for q in queries:
            t0 = time.time()
            try:
                posts = facebook._scrape_group(page, "", cfg, full_url=_url(q))
            except Exception as e:
                print(f"  [fb_search] '{q}': ошибка {str(e)[:80]}")
                posts = {}
            ads = facebook._to_ads(posts, "", f"поиск FB: {q}", excl)
            facebook.complete(page, ads, cfg.get("fb_details", 30))
            ads = [a for a in ads if _here(a)]  # поиск FB идёт по всей стране — только свой город (от пользователя 24.11)
            if on_batch and ads:
                on_batch(ads)
            out += ads
            print(f"  [fb_search] '{q}': постов {len(posts)}, объявлений {len(ads)}, {round(time.time() - t0)} с")
            time.sleep(random.uniform(2, 4))
        ctx.close()
    return out
