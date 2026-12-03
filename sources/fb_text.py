# Разбор текста поста Facebook (интерфейс на русском, вьетнамском или английском):
# отрезать шапку (автор, «Подписаться», время) и хвост (подписи к фото, кнопки), достать время публикации.
import re
import time
from datetime import datetime  # время FB — в часовом поясе этого компьютера

MORE_BUTTONS = ["Ещё", "Xem thêm", "See more"]

_MONTHS = {  # русские (именительный и родительный), английские
    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6, "июл": 7, "август": 8,
    "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}
_TAIL = ["Ещё", "Показать перевод", "Возможно, это изображение", "Нет описания фото", "Поделился",
         "Комментировать", "Нравится", "Xem bản dịch", "Có thể là hình ảnh", "Thích", "Bình luận", "Chia sẻ",
         "See translation", "May be an image", "Like", "Comment", "Share", "Xem thêm", "See more"]
_HEADER_JUNK = re.compile(r"^(·|Подписаться|Theo dõi|Follow|\s*)$")


def _month(word):
    w = word.lower()
    for k, v in sorted(_MONTHS.items(), key=lambda x: -len(x[0])):
        if w.startswith(k):
            return v
    return None


def _abs_time(line):
    """'Среда, 11 ноябрь 2026 г. в 10:14' / '11 tháng 11, 2026 lúc 10:14' / 'November 11, 2026 at 10:14 AM'."""
    m = re.search(r"(\d{1,2})\s+([A-Za-zА-Яа-яё]+)\s+(\d{4}).*?(\d{1,2}):(\d{2})", line)
    if m and _month(m.group(2)):
        d, mo, y, h, mi = int(m.group(1)), _month(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        return datetime(y, mo, d, h, mi).timestamp()
    m = re.search(r"(\d{1,2})\s+tháng\s+(\d{1,2}),?\s+(\d{4}).*?(\d{1,2}):(\d{2})", line)
    if m:
        d, mo, y, h, mi = map(int, m.groups())
        return datetime(y, mo, d, h, mi).timestamp()
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4}).*?(\d{1,2}):(\d{2})\s*(AM|PM)?", line)
    if m and _month(m.group(1)):
        h = int(m.group(4)) % 12 + (12 if m.group(6) == "PM" else 0) if m.group(6) else int(m.group(4))
        return datetime(int(m.group(3)), _month(m.group(1)), int(m.group(2)), h, int(m.group(5))).timestamp()
    return None


_REL = [  # (регэксп, секунд на единицу)
    (r"(\d+)\s*(мин|phút|min|m)\b", 60), (r"(\d+)\s*(ч|час|giờ|h|hr)\b", 3600),
    (r"(\d+)\s*(дн|день|дня|ngày|d)\b", 86400), (r"(\d+)\s*(нед|tuần|w)\b", 604800),
]


def _rel_time(line):
    s = line.lower().replace("\xa0", " ").strip()
    if re.search(r"только что|vừa xong|just now", s):
        return time.time()
    if re.search(r"около часа|1 giờ trước|an hour ago", s):
        return time.time() - 3600
    if re.search(r"вчера|hôm qua|yesterday", s):
        return time.time() - 86400
    if len(s) > 25:
        return None
    for rx, mult in _REL:
        m = re.match(rx, s)
        if m:
            return time.time() - int(m.group(1)) * mult
    return None


def parse_post(text):
    """-> (тело объявления, время публикации или None)."""
    lines = [l.replace("\xa0", " ").replace(" ", " ").strip() for l in text.split("\n")]
    posted, body_start = None, 0
    # шапка — первые ~12 строк до последней строки со временем/«·»
    for i, l in enumerate(lines[:14]):
        t = _abs_time(l) or _rel_time(l)
        if t:
            posted = posted or t
            body_start = i + 1
        elif l == "·" and posted:
            body_start = i + 1
    body = []
    for l in lines[body_start:]:
        # кнопки — целой строкой («Shared washing machine.» начинается с «Share», но это текст; 26.11);
        # началом строки — только длинные пометки («Возможно, это изображение …», «Поделился(-ась) …»)
        if any(l == t or (len(t) > 12 and l.startswith(t)) or (t == "Поделился" and l.startswith(t)) for t in _TAIL):
            break
        if not body and _HEADER_JUNK.match(l):
            continue
        body.append(l)
    out = "\n".join(body).strip()
    out = re.sub(r"\s*(Показать меньше|Ẩn bớt|See less)\s*$", "", out)
    out = re.sub(r"\s*(\.\.\.|…)\s*(Ещё|Xem thêm|See more)\s*$", "…", out)
    return out, posted
