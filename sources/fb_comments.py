# Предложения жилья в КОММЕНТАРИЯХ групп FB (от пользователя 24.11: «люди не выкладывают, а предлагают квартиры в
# комментариях — под постами "ищу квартиру" и под постами других квартир»). Вызывает sources/facebook.py после группы.
# Как FB показывает комментарий (проверено 24.11): div[role="article"] с aria-label «Комментарий Имя 2 нед. назад»
# (по-вьетнамски «Bình luận…», по-английски «Comment by…»); так же делает открытый парсер jwmoss/forage.
# Посты открываются пачками по 4 вкладки; комментарий = объявление, если в нём аренда и цена или телефон.
import hashlib
import random
import re
import time

from core.district import district as _district
from core.district import plain
from core.price import rent_price

_EXPAND = r"""() => {
  const d = Array.from(document.querySelectorAll('[role="dialog"]')).sort((a, b) => b.innerText.length - a.innerText.length)[0] || document;
  let n = 0;
  d.querySelectorAll('[role="button"]').forEach(b => {
    const t = (b.innerText || '').trim();
    if (t.length < 60 && /^(Посмотреть (ещё|еще|все|предыдущие)|Показать (ещё|еще)|Все ответы|\d+ (ответ|ответа|ответов)|Xem thêm bình luận|Xem tất cả|Xem \d+ phản hồi|\d+ phản hồi|View more|View all|View \d+ repl|Ещё|Xem thêm|See more)/i.test(t)) {
      try { b.click(); n++; } catch (e) {}
    }
  });
  return n;
}"""

_COMMENTS = r"""() => {
  const d = Array.from(document.querySelectorAll('[role="dialog"]')).sort((a, b) => b.innerText.length - a.innerText.length)[0] || document;
  return Array.from(d.querySelectorAll('[role="article"]'))
    .filter(a => /^(Комментарий|Ответ|Bình luận|Phản hồi|Comment|Reply)/i.test(a.getAttribute('aria-label') || ''))
    .map(a => ({label: a.getAttribute('aria-label') || '', text: a.innerText || '',
                link: (Array.from(a.querySelectorAll('a[href*="comment_id"]')).map(x => x.href)[0]) || ''}));
}"""

_OFFER = re.compile(r"(?<![a-z])(phong|can ho|studio|cho thue|nha nguyen can|nha rieng|con phong|co phong|trong phong|"
                    r"trong|duplex|gac|chdv|mini|apartment|room|for rent|сдаю|комнат|квартир)(?![a-z])")
_PHONE = re.compile(r"(?<!\d)0\d{2,3}[\s.\-]?\d{3}[\s.\-]?\d{3,4}(?!\d)")
_UI = re.compile(r"^(Нравится|Ответить|Поделиться|Подписаться|Показать перевод|ИИ-контент|Изменено|Автор|Thích|"
                 r"Phản hồi|Trả lời|Chia sẻ|Xem bản dịch|Like|Reply|Share|See translation|Author|Follow|·|"
                 r"\d+\s*(мин|ч|дн|нед|г|phút|giờ|ngày|tuần|m|h|d|w|y)\.?)$", re.I)
_AGE_RU = re.compile(r"(\d+)\s*(мин|ч|дн|нед|г|phút|giờ|ngày|tuần|m|h|d|w|y)\b", re.I)
_UNIT = {"мин": 60, "phút": 60, "m": 60, "ч": 3600, "giờ": 3600, "h": 3600, "дн": 86400, "ngày": 86400, "d": 86400,
         "нед": 604800, "tuần": 604800, "w": 604800, "г": 31536000, "y": 31536000}


def _age(label):
    m = _AGE_RU.search(label or "")
    return int(m.group(1)) * _UNIT[m.group(2).lower()] if m else None


def _parse(c, post_url, gname, max_age, ask=None):
    """ask — текст поста «ищу жильё», если комментарий под ним: тогда ответ «Ib 0353…» тоже предложение
    (проверено 25.11: под «ищу» пишут коротко — телефон и место, без слова «phòng»)."""
    label = c["label"]
    author = re.sub(r"^(Комментарий|Ответ|Bình luận|Phản hồi|Comment|Reply)\S*\s*(от|của|by)?\s*", "", label, flags=re.I)
    author = re.split(r"\s+\d+\s*(мин|ч|дн|нед|г|phút|giờ|ngày|tuần)", author)[0].strip()
    age = _age(label)
    if age is not None and age > max_age:
        return None  # старый комментарий
    lines = [l.strip() for l in c["text"].split("\n") if l.strip()]
    body = "\n".join(l for l in lines if not _UI.match(l) and l != author)
    low = plain(body)
    price, phone = rent_price(body), _PHONE.search(body)
    if not price and not phone:
        return None  # «ib», «up», смайлы — не предложение
    if ask is None and (len(body) < 12 or not _OFFER.search(low)):
        return None  # под объявлением — нужна аренда в тексте (иначе реклама wifi, вопросы)
    if ask is not None and len(body) < 8:
        return None
    first = next((l for l in body.split("\n") if len(l) > 5), body)[:110]
    # текст самого «ищу» в объявление не кладём: в нём «tìm gấp», «cần thuê» — фильтр мусора выкинул бы ответ
    where = f"{gname} · ответ на «ищу»" if ask is not None else f"{gname} · комментарий"
    norm = re.sub(r"\W+", "", low)[:200]
    return {
        "id": f"fbc:{hashlib.md5(norm.encode('utf-8')).hexdigest()[:16]}",
        "source": "Facebook",
        "url": c["link"] or post_url,
        "title": f"💬 {author}: " + first,
        "price": price,
        "district": _district(body),
        "area_m2": None,
        "image": None,
        "text": f"[{where}] {body}"[:1500],
        "posted_at": time.time() - (age or 0),
    }


_AUTHOR = re.compile(r"^(Автор|Tác giả|Author)$", re.M)


def collect(ctx, urls, gname, max_age=2 * 86400, k=4, asks=None, author_out=None):
    """Открыть посты (до k вкладок сразу), раскрыть комментарии, вернуть объявления из комментариев-предложений.
    asks — {url поста «ищу»: его текст}."""
    out, seen, asks = [], set(), asks or {}
    if not urls:
        return out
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
                    pg.bring_to_front()  # фоновая вкладка может не подгрузить комментарии
                    pg.wait_for_selector('[role="dialog"], [role="article"]', timeout=12000)
                    pg.wait_for_timeout(2500)
                    for _ in range(2):  # «Посмотреть ещё комментарии», «N ответов»
                        if not pg.evaluate(_EXPAND):
                            break
                        pg.wait_for_timeout(1200)
                    for c in pg.evaluate(_COMMENTS):
                        if author_out is not None and _AUTHOR.search(c["text"]):  # ответы автора поста: там цена
                            author_out.setdefault(u, []).append(c["text"])  # (от пользователя 26.11)
                        ad = _parse(c, u, gname, max_age, asks.get(u))
                        if ad and ad["id"] not in seen:
                            seen.add(ad["id"])
                            out.append(ad)
                except Exception:
                    pass
            time.sleep(random.uniform(0.5, 1.2))
    finally:
        for t in tabs:
            try:
                t.close()
            except Exception:
                pass
    return out
