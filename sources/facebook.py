# Facebook-группы текущего города: открывает группы из fb_groups_<город>.txt (сортировка "новые"), листает ленту,
# раскрывает "Ещё/Xem thêm", вынимает текст, ссылку, фото, время; цену ищет в тексте (core/price.py).
import hashlib
import json
import random
import re
import time
from pathlib import Path

from core import cities
from core.district import district as _district
from core.district import plain
from core.filters import is_roommate
from core.price import rent_price
from sources.browser import open_browser
from sources.fb_text import parse_post
from sources.login import has_cookie

ROOT = Path(__file__).resolve().parent.parent


def groups_file():
    return ROOT / f"fb_groups_{cities.CURRENT['key']}.txt"


def rotation_file():
    return ROOT / "data" / f"fb_rotation_{cities.CURRENT['key']}.txt"


# JS: собрать посты ленты
_EXTRACT = """
() => Array.from(document.querySelectorAll('div[role="feed"] > div')).map(el => {
  const text = (el.querySelector('div[data-ad-preview="message"], div[data-ad-comet-preview="message"]') || el).innerText || '';
  const links = Array.from(el.querySelectorAll('a[href]')).map(a => ({h: a.href, t: (a.innerText||'').trim()}));
  const imgs = Array.from(el.querySelectorAll('img')).filter(i => i.naturalWidth > 150).map(i => i.currentSrc || i.src);
  return {text, links, img: imgs[0] || null, imgs: [...new Set(imgs)].slice(0, 5)};
})
"""


def discover_groups(page):
    """Ищет группы аренды города через поиск Facebook (запросы — core/cities.py) и дописывает новые в файл групп."""
    import urllib.parse
    found = {}
    for q in cities.CURRENT["group_queries"]:
        page.goto("https://www.facebook.com/search/groups/?q=" + urllib.parse.quote(q), wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        for _ in range(3):
            page.mouse.wheel(0, 2500)
            page.wait_for_timeout(1500)
        for a in page.query_selector_all('a[href*="/groups/"]'):
            href = a.get_attribute("href") or ""
            name = (a.inner_text() or "").strip().split("\n")[0]
            m = re.match(r"https://www\.facebook\.com/groups/([^/?#]+)", href)
            if m and m.group(1) not in ("feed", "discover", "joins", "create") and name:
                found.setdefault(f"https://www.facebook.com/groups/{m.group(1)}", name)
        print(f"    '{q}': групп всего {len(found)}")
    have = set(load_groups())
    new = {u: n for u, n in found.items() if u not in have and _group_ok(n)}
    with open(groups_file(), "a", encoding="utf-8") as f:
        for u, n in new.items():
            f.write(f"{u}   # {n}\n")
    return len(new)


def load_groups(with_names=False):
    path = groups_file()
    if not path.exists():
        return []
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line, _, name = raw.partition("#")
        line = line.strip()
        if "facebook.com/groups/" in line:
            url = line.split("?")[0].rstrip("/")
            out.append((url, name.strip()) if with_names else url)
    return out


# отбор групп по названию: про аренду и про этот город; не попутки/работа/продажа
_RENT = ["phong", "tro", "thue", "can ho", "o ghep", "chdv", "homestay", "nha nguyen can", "share", "rent",
         "apartment", "аренд", "жиль", "квартир"]
_JUNK = ["xe ghep", "viec lam", "tuyen", "mua ban", "ban nha", "nha dat ban", "oto", "xe may",
         "mat bang", "matbang", "kinh doanh", "shophouse", "van phong"]  # помещения под бизнес


def _group_ok(name):
    low = plain(name)
    if not name:
        return True  # добавлена вручную без названия
    return (any(w in low for w in _RENT) and not any(w in low for w in _JUNK)
            and any(w in low for w in cities.CURRENT["group_must"]))


def pick_groups(cfg):
    """Порция групп на проход по рейтингу (от пользователя 26.11: «группа 10-й раз без постов — в самый конец,
    чтобы быстрее находить через популярные»): рейтинг — среднее свежих постов за последние 10 проходов
    (data/fb_group_score_<город>.json). Первые 3/4 порции — лучшие группы, 1/4 — по кругу из остальных
    (новые и редкие тоже проверяются). 10+ проходов подряд пусто — в конец очереди."""
    good = []
    for url, name in load_groups(with_names=True):
        if _group_ok(name):
            good.append((0 if any(w in plain(name) for w in cities.CURRENT["central"]) else 1, url))
    if not good:
        return [], 0, 0
    sc, dead = _score(), _dead()

    def rank(x):
        prio, u = x
        h = sc.get(u)
        avg = sum(h) / len(h) if h else 3.0  # новая группа — как средняя: пусть проверится
        return (dead.get(u, 0) >= 10, -avg, dead.get(u, 0), prio)  # пока истории нет — меньше пустых подряд выше
    urls = [u for _, u in sorted(good, key=rank)]
    n = min(cfg.get("fb_groups_per_pass", 40), len(urls))
    top_n = n - n // 4
    top, rest = urls[:top_n], urls[top_n:]
    k = min(n - top_n, len(rest))
    try:
        start = int(rotation_file().read_text()) % max(len(rest), 1)
    except (OSError, ValueError):
        start = 0
    _mark_done(start + k, max(len(rest), 1))
    print(f"  [facebook] рейтинг: лучшие {len(top)} + по кругу {k} из {len(rest)} (пусто 10+ проходов: "
          f"{sum(1 for u in urls if dead.get(u, 0) >= 10)})")
    return top + (rest + rest)[start:start + k], None, None


def _score_file():
    return ROOT / "data" / f"fb_group_score_{cities.CURRENT['key']}.json"


def _score():
    """{url группы: свежих постов за каждый из последних 10 проходов}"""
    try:
        import json
        return json.loads(_score_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _dead_file():
    return ROOT / "data" / f"fb_group_empty_{cities.CURRENT['key']}.json"


def _dead():
    """{url группы: сколько проходов подряд в ней не было свежих объявлений}"""
    try:
        import json
        return json.loads(_dead_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _mark_fresh(url, n):
    import json
    d = _dead()
    d[url] = 0 if n else d.get(url, 0) + 1
    sc = _score()
    sc[url] = (sc.get(url, []) + [n])[-10:]
    try:
        _score_file().write_text(json.dumps(sc, ensure_ascii=False, indent=0), encoding="utf-8")
    except OSError:
        pass
    try:
        _dead_file().write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
    except OSError:
        pass


def _mark_done(pos, total):
    """Запомнить, что группа обработана: следующий запуск начнёт со следующей."""
    try:
        rotation_file().parent.mkdir(exist_ok=True)
        rotation_file().write_text(str(pos % total))
    except OSError:
        pass


def _age_seconds(s):
    s = (s or "").lower().strip()
    if not s:
        return None
    if "vừa xong" in s or "just now" in s:
        return 0
    if "hôm qua" in s or "yesterday" in s or "вчера" in s:
        return 86400
    if "только что" in s:
        return 0
    # интерфейс FB по-русски: «5 мин.», «3 ч.», «2 дн.», «1 нед.» (и «23 ноября» — старше недели)
    m = re.match(r"^(\d+)\s*(phút|giờ|ngày|tuần|мин|ч|дн|нед|г|m|h|d|w|y|min|mins|hr|hrs)(?![a-zа-яà-ỹ])", s)
    if not m:
        if re.match(r"^\d{1,2}\s+(янв|фев|мар|апр|мая|июн|июл|авг|сен|окт|ноя|дек)", s):
            return 8 * 86400  # дата вместо «N дн.» — старше недели
        return None
    n, u = int(m.group(1)), m.group(2)
    mult = {"phút": 60, "m": 60, "min": 60, "mins": 60, "мин": 60, "giờ": 3600, "h": 3600, "hr": 3600, "hrs": 3600,
            "ч": 3600, "ngày": 86400, "d": 86400, "дн": 86400, "tuần": 604800, "w": 604800, "нед": 604800,
            "г": 31536000, "y": 31536000}[u]
    return n * mult


def _post_url(links):
    for l in links:
        h = l["h"]
        if (re.search(r"/groups/[^/]+/(posts|permalink)/\d+", h) or "story_fbid=" in h
                or re.search(r"facebook\.com/[^/?#]+/posts/\w+", h)):  # и посты профилей/страниц (поиск)
            return h.split("?")[0] if "/posts/" in h or "/permalink/" in h else h
    for l in links:  # в поиске по постам: /groups/ID/?multi_permalinks=POST
        m = re.search(r"/groups/([^/?]+)/\?multi_permalinks=(\d+)", l["h"])
        if m:
            return f"https://www.facebook.com/groups/{m.group(1)}/posts/{m.group(2)}/"
    return None


def _time_link(links):
    for l in links:
        if _age_seconds(l["t"]) is not None:
            return l
    return None


# JS: раскрыть "Xem thêm" и "навести" на ссылки ленты (Facebook подставляет настоящий адрес поста) — разом, без ожиданий
_PREPARE = """
() => {
  const feed = document.querySelector('div[role="feed"]'); if (!feed) return 0;
  let n = 0;
  feed.querySelectorAll('div[role="button"]').forEach(b => {
    const t = (b.innerText || '').trim();
    if (t === 'Ещё' || t === 'Xem thêm' || t === 'See more') { try { b.click(); n++; } catch (e) {} }
  });
  feed.querySelectorAll('a[role="link"]').forEach(a => {
    for (const ev of ['mouseover', 'mouseenter', 'mousemove']) a.dispatchEvent(new MouseEvent(ev, {bubbles: true}));
    a.dispatchEvent(new FocusEvent('focusin', {bubbles: true}));
  });
  return n;
}
"""


def _scrape_group(page, url, cfg, full_url=None):
    page.goto(full_url or url + "/?sorting_setting=CHRONOLOGICAL", wait_until="domcontentloaded")
    try:
        page.wait_for_selector('div[role="feed"]', timeout=12000)
    except Exception:
        return {}  # нет ленты: закрытая группа, не вступили, или страница не загрузилась
    page.wait_for_timeout(1500)
    seen = {}
    max_age = cfg.get("max_age_days", 2) * 86400
    for _ in range(cfg.get("fb_scrolls_per_group", 5)):
        for _ in range(4):  # раскрывать «Ещё», пока есть что раскрывать (цена часто под ним)
            if not page.evaluate(_PREPARE):
                break
            page.wait_for_timeout(900)
        page.evaluate(_PREPARE)  # «навести» на ссылки уже раскрытых постов
        page.wait_for_timeout(300)
        batch = page.evaluate(_EXTRACT)
        ages = [a for a in (_age_seconds((_time_link(p["links"]) or {}).get("t")) for p in batch[-6:]) if a is not None]
        for p in batch:
            text = p["text"].strip()
            if len(text) < 15:  # «Tìm trọ gần đhnt, dưới 2tr» — короткое «ищу», под ним предложения
                continue
            key = hashlib.md5(text[:300].encode("utf-8")).hexdigest()[:16]
            if key not in seen or len(text) > len(seen[key]["text"].strip()):
                seen[key] = p  # раскрытая (длинная) версия важнее свёрнутой
        if ages and min(ages) > max_age:
            break  # лента дошла до постов старше срока — дальше листать незачем (от пользователя 24.11: быстрее)
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(random.randint(1200, 2000))
    return seen


_RENT_BODY = ["phòng", "trọ", "thuê", "căn hộ", "studio", "ở ghép", "chdv", "duplex", "gác", "nhà nguyên căn", "ktx"]


_SALE = re.compile(r"(?<![a-z])(ban nha|ban gap|can ban|ban dat|ban can|chinh chu ban|sang nhuong)(?![a-z])"
                   r"|\d+[.,]?\d*\s*ty(?![a-z])|\d+\s*ty\d")


# «ищу жильё» шире списка exclude_words: без ударений, вопросы «còn nhà trống… cho em xin giá» (проверено 25.11 —
# под такими постами в комментариях и предлагают квартиры, от пользователя: «вручную нашёл много»)
_SEEK = re.compile(r"(?<![a-zа-я])(ищу|ищем|ищет|нужн[аоы] (квартир|комнат|жиль|студи)|сним(у|ем)|looking for|"
                   r"can (tim|thue|kiem)|tim (phong|nha|can|tro|cho|studio)|kiem (phong|tro|nha|can)|muon thue|"
                   r"con (phong|nha|can|studio)[^.?\n]{0,40}(khong|ko)(?![a-z])|cho (em|minh|toi) (hoi|xin gia))")


def _to_ads(posts, group_url, gname, excl, seeking=None):
    """seeking — сюда (url, текст) постов «ищу жильё»: в их комментариях предлагают квартиры (sources/fb_comments.py)."""
    out, seen_urls = [], set()
    for key, p in posts.items():
        url = _post_url(p["links"])
        if not url or url in seen_urls:
            continue  # не пост (виджеты ленты) или тот же пост повторно
        seen_urls.add(url)
        body, posted = parse_post(p["text"])
        low = body.lower()
        mate = is_roommate(body)  # «tìm bạn ở ghép» — сдают место у себя (раздел «Интересное»), это не «ищу жильё»
        asks = any(w in low[:120] for w in excl) or (_SEEK.search(plain(body[:150]))
                                                     and not re.match(r"\W*(cho thue|lvcc|сда)", plain(body)))
        if not mate and seeking is not None and asks and "sang nhượng" not in low[:120]:
            seeking.append((url, body))  # «ищу» — объявлением не считаем, но комментарии под ним читаем
        if len(body) < 15 or (asks and not mate) or not any(w in low for w in _RENT_BODY):
            continue  # слишком коротко, «ищу комнату» или вообще не про аренду
        if _SALE.search(plain(body[:300])):
            continue  # продажа («bán nhà», «1ty900» — цена в миллиардах)
        first_line = next((l for l in body.split("\n") if len(l.strip()) > 5), body[:90])
        # одно объявление часто постят в 5–10 групп — id по тексту склеивает такие повторы
        norm = re.sub(r"\W+", "", low)[:200]
        out.append({
            "id": f"fb:{hashlib.md5(norm.encode('utf-8')).hexdigest()[:16]}",
            "source": "Facebook",
            "url": url,
            "title": first_line.strip()[:140],
            "price": rent_price(body),
            "district": _district(body),
            "area_m2": None,
            "image": p["img"],
            "images": json.dumps(p.get("imgs") or []) if len(p.get("imgs") or []) > 1 else None,  # коллаж на сайте ru1
            "text": f"[{gname}] {body}"[:1500],
            "posted_at": posted,
        })
    return out


_POST_TEXT = """
() => {
  // пост открывается во всплывающем окне «Публикация …»; берём окно с самым длинным текстом
  const boxes = Array.from(document.querySelectorAll('div[role="dialog"]'))
    .filter(d => d.offsetParent !== null && /Публикация|Bài viết của|Post/.test((d.innerText || '').slice(0, 200)));
  // пост личной страницы (/имя/posts/pfbid…, из поиска FB) открывается обычной страницей, без окна (26.11)
  const mains = Array.from(document.querySelectorAll('div[role="main"] div[role="article"]'));
  const box = (boxes.length ? boxes : mains).sort((a, b) => b.innerText.length - a.innerText.length)[0];
  if (!box) return '';
  let n = 0;
  box.querySelectorAll('div[role="button"]').forEach(b => { const t = (b.innerText || '').trim();
    if (t === 'Ещё' || t === 'Xem thêm' || t === 'See more') { try { b.click(); n++; } catch (e) {} } });
  const art = box.querySelector('div[role="article"]') || box;
  return (n ? '\u0001' : '') + (art.innerText || '');
}
"""


_DIALOG_READY = """() => Array.from(document.querySelectorAll('div[role="dialog"]')).some(d => d.offsetParent !== null
  && /Публикация|Bài viết của|Post/.test((d.innerText || '').slice(0, 200)) && (d.innerText || '').length > 200)"""


def full_text(page, url):
    """Открыть пост и взять полный текст (в ленте он обрезан на «…», цена часто ниже). '' — не вышло."""
    try:
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_selector('div[role="dialog"], div[role="main"] div[role="article"]', timeout=10000)
        page.wait_for_timeout(2500)
        if page.evaluate(_POST_TEXT).startswith("\u0001"):
            page.wait_for_timeout(900)  # раскрыли «Ещё»
        raw = page.evaluate(_POST_TEXT).lstrip("\u0001")
        raw = re.split(r"\n(?:Показать перевод|Xem bản dịch|See translation|Все реакции|Нравится\n|Комментировать как)", raw)[0]
        return parse_post(raw)[0].strip()
    except Exception:
        return ""


_OPENED = {}  # url -> полный текст (на время работы бота)


def _full_many(ctx, urls, k=4):
    """Как full_text, но пачками по k вкладок одновременно. -> {url: полный текст или ''}."""
    out = {}
    tabs = [ctx.new_page() for _ in range(min(k, len(urls)))]
    try:
        for i in range(0, len(urls), len(tabs)):
            batch = list(zip(tabs, urls[i:i + len(tabs)]))
            for pg, u in batch:
                try:
                    pg.goto(u, wait_until="commit", timeout=20000)
                except Exception:
                    pass
            for pg, u in batch:
                try:
                    pg.wait_for_selector('div[role="dialog"], div[role="main"] div[role="article"]', timeout=10000)
                    pg.wait_for_timeout(2000)
                    if "/groups/" in u:  # пост группы — окно «Публикация» рисуется позже ленты; без ожидания брали ленту (27.11)
                        for _ in range(8):
                            if pg.evaluate(_DIALOG_READY):
                                break
                            pg.wait_for_timeout(1000)
                    if pg.evaluate(_POST_TEXT).startswith("\u0001"):
                        pg.wait_for_timeout(2200)  # раскрыли «Ещё» — текст дорисовывается не сразу (26.11)
                    raw = pg.evaluate(_POST_TEXT).lstrip("\u0001")
                    raw = re.split(r"\n(?:Показать перевод|Xem bản dịch|See translation|Все реакции|Нравится\n|Комментировать как)", raw)[0]
                    out[u] = parse_post(raw)[0].strip()
                except Exception:
                    out[u] = ""
            time.sleep(random.uniform(0.5, 1.2))
    finally:
        for t in tabs:
            try:
                t.close()
            except Exception:
                pass
    return out


def complete(page, ads, limit=15):
    """Объявления без цены: дочитать пост целиком и найти цену. Меняет ads на месте, открывает не больше limit."""
    n = 0
    todo = [a["url"] for a in ads if (a["price"] is None or a["text"].rstrip().endswith("…")) and not _OPENED.get(a["url"])]
    todo = list(dict.fromkeys(todo))[:limit]
    if todo:  # открыть сразу в нескольких вкладках (от пользователя 24.11: «параллельно, быстрее»)
        _OPENED.update(_full_many(page.context, todo, 4))
        n = len(todo)
    for a in ads:
        cut = a["text"].rstrip().endswith("…")  # обрезано в ленте: цена/телефон часто ниже
        if a["price"] is not None and not cut:
            continue
        text = _OPENED.get(a["url"], "")
        head = re.sub(r"\W+", "", a["text"].split("] ", 1)[-1])[:25]  # тот же пост, не чужой из ленты (27.11)
        if len(text) > len(a["text"].split("] ", 1)[-1]) and head in re.sub(r"\W+", "", text):
            gname = a["text"].split("] ", 1)[0] + "] " if a["text"].startswith("[") else ""
            a["text"] = (gname + text)[:1500]
            a["price"] = rent_price(text)  # цена из полного описания главнее обрезка
            a["district"] = a["district"] or _district(text)
    return n


def _outreach(page, g, cfg):
    """Рассылка «ищу» во время поиска, в том же браузере (от пользователя 26.11: «рассылка и поиск в одно время»).
    config outreach.posts_in_pass; posts_extra_per_group — сколько ещё групп без поста взять из всего списка."""
    o = cfg.get("outreach", {})
    if not o.get("posts_in_pass"):
        return
    try:
        import importlib
        from outreach import journal, post_auto
        importlib.reload(post_auto)
        j = journal.load()
        days = o.get("repost_days", 4)
        extra = [u for u in load_groups() if u != g and journal.can_post(journal.group(j, u), days)
                 and time.strftime("%Y-%m-%d") not in (journal.group(j, u).get("joined_day"), journal.group(j, u).get("fail_day"))][:o.get("posts_extra_per_group", 1)]
        for u in [g] + extra:
            if post_auto.act(page, u, cfg, j):
                time.sleep(random.uniform(20, 45))
    except Exception as e:
        print(f"  [рассылка] ошибка {str(e)[:80]}")


def fetch(cfg, groups=None, on_batch=None):
    """on_batch(ads) вызывается после КАЖДОЙ группы — run.py сразу сохраняет и обновляет страницу."""
    from playwright.sync_api import sync_playwright

    total = start = None
    if groups is None:
        groups, total, start = pick_groups(cfg)
        if groups:
            print(f"  [facebook] в этот проход {len(groups)} групп")
    if not groups:
        print(f"  [facebook] {groups_file().name} пуст — группы найдутся после входа")
        return []
    excl = [w.lower() for w in cfg.get("exclude_words", [])]
    out = []
    with sync_playwright() as pw:
        ctx = open_browser(pw, headless=cfg.get("fb_headless", False))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not has_cookie(ctx, "https://www.facebook.com", "c_user"):
            print("  [facebook] нет входа — пропускаю")
            ctx.close()
            return []
        for i, g in enumerate(groups):
            t0 = time.time()
            try:
                posts = _scrape_group(page, g, cfg)
                gname = (page.title() or g).replace(" | Facebook", "").lstrip("(0123456789) ")
            except Exception as e:
                print(f"  [facebook] {g}: ошибка {str(e)[:80]}")
                posts, gname = {}, g
            seeking = []
            ads = _to_ads(posts, g, gname, excl, seeking)
            complete(page, ads, cfg.get("fb_details", 30))  # цена под «Ещё» — дочитать пост
            limit = cfg.get("fb_comments", 3)  # сколько постов-объявлений открывать ради комментариев (там чаще вопросы)
            seek_lim = cfg.get("fb_comments_seek", 15)  # постов «ищу» — под ними и предлагают квартиры
            if limit or seek_lim:  # предложения в комментариях (sources/fb_comments.py)
                try:
                    from sources import fb_comments
                    max_age = cfg.get("max_age_days", 2) * 86400
                    fresh = [a["url"] for a in ads if not a.get("posted_at") or time.time() - a["posted_at"] < max_age]
                    from core.price import text_price
                    # цены нет в посте — открыть комментарии: автор часто пишет цену там (от пользователя 26.11)
                    noprice = [a for a in ads if text_price(a.get("title"), a.get("text")) is None][:cfg.get("fb_comments_noprice", 10)]
                    urls = list(dict.fromkeys([u for u, _ in seeking][:seek_lim] + [a["url"] for a in noprice] + fresh[:limit]))
                    auth = {}
                    got = fb_comments.collect(page.context, urls, gname, max_age, cfg.get("parallel_tabs", 4),
                                              asks=dict(seeking), author_out=auth)
                    for a in noprice:
                        if auth.get(a["url"]):
                            a["text"] = (a.get("text") or "") + "\n[ответ автора в комментариях] " + " / ".join(
                                re.sub(r"\s+", " ", t)[:200] for t in auth[a["url"]])
                    if auth:
                        print(f"  [facebook] цена из ответов автора: постов {sum(1 for a in noprice if auth.get(a['url']))}")
                    print(f"  [facebook] комментарии: открыто постов {len(urls)} («ищу» {len(seeking)}), предложений {len(got)}")
                    ads += got
                except Exception as e:
                    print(f"  [facebook] комментарии: ошибка {str(e)[:80]}")
            if on_batch and ads:
                on_batch(ads)
            out += ads
            _outreach(page, g, cfg)  # пост «ищу» в эту группу + ещё в одну, где не писали (outreach/post_auto.act)
            fresh = [a for a in ads if not a.get("posted_at") or time.time() - a["posted_at"] < cfg.get("max_age_days", 2) * 86400]
            _mark_fresh(g, len(fresh))  # мёртвые группы пропускаются (pick_groups)
            if total:
                _mark_done(start + i + 1, total)
            print(f"  [facebook] {i + 1}/{len(groups)} {gname[:40]}: постов {len(posts)}, {round(time.time() - t0)} с")
            time.sleep(random.uniform(1, 2.5))
        try:  # старые объявления без цены в базах — дочитать (sources/fb_recheck.py, 27.11)
            from sources import fb_recheck
            fb_recheck.run(ctx, cfg, cfg.get("fb_recheck", 40))
        except Exception as e:
            print(f"  [facebook] дочитать старые: ошибка {str(e)[:80]}")
        ctx.close()
    return out
