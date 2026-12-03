# Коммуналка из текста объявления: свет, вода, wifi, сборы -> примерная доплата в месяц (₫) и короткая пометка.
# Нет данных — типичные тарифы Нячанга (см. DEFAULT). «bao điện nước» — включено. Самотест: python -m core.utilities
import re

from core.district import plain

KWH = 150          # расход на одного в месяц, кВт·ч (кондиционер по вечерам)
WATER_M3 = 4       # воды на одного, м³
DEFAULT = {"e": 3500 * KWH, "w": 100_000, "i": 100_000}  # свет 3,5к/кВт·ч, вода 100к, wifi 100к
STATE_KWH = 2500   # «giá nhà nước / giá dân» — тариф EVN, в среднем

_NUM = r"(\d+(?:[.,]\d+)?)\s*(k\d?|k|nghin|ngan|d|vnd|tr)?"
_INCL = re.compile(r"(bao|mien phi|free|da gom|gom|bao gom|khong tinh|khong mat)\s*(tien\s*)?(het|tat ca|dien nuoc|dien,? nuoc|"
                   r"dien|nuoc|wifi|internet|phi)|all included|включен|(dien nuoc|dien,? nuoc)\s*(free|mien phi)")


def _amount(m):
    """'3.5','k' -> 3500; '3','k5' -> 3500; '100','k' -> 100000; '3500',None -> 3500."""
    v = float(m.group(1).replace(",", "."))
    u = m.group(2) or ""
    if u.startswith("k"):
        v = v * 1000 + (int(u[1]) * 100 if len(u) == 2 else 0)
    elif u == "tr":
        v *= 1_000_000
    elif v < 10:  # «điện 3.5» = 3,5 тыс.
        v *= 1000
    elif "." in m.group(1) and len(m.group(1).split(".")[1]) == 3:  # 3.500
        v = float(m.group(1).replace(".", ""))
    return v


def _find(low, words, span=28):
    """Первое число после слова (в пределах span символов): (сумма, хвост после числа)."""
    for m in re.finditer(r"(?<![a-z])(" + words + r")(?![a-z])", low):
        tail = low[m.end():m.end() + span]
        n = re.search(_NUM, tail)
        if n and not re.search(r"(free|mien phi|bao)", tail[:n.start()]):
            return _amount(n), tail[n.end():n.end() + 12]
        if re.match(r"[^\d]{0,10}(free|mien phi|0d|0 d)", tail):
            return 0, ""
    return None, ""


def extras(text):
    """-> (доплата ₫/мес, пометка, оценка_ли). Оценка — когда тарифа в тексте нет и взято типичное."""
    low = plain(text)
    got, note, guess = {}, [], []
    incl = _INCL.findall(low)
    flat = " ".join(" ".join(x) for x in incl)
    if re.search(r"het|tat ca|all included|включен", flat):
        return 0, "всё включено", False
    if "dien" in flat:
        got["e"] = 0; note.append("свет вкл.")
    if "nuoc" in flat:
        got["w"] = 0; note.append("вода вкл.")
    if re.search(r"wifi|internet", flat):
        got["i"] = 0; note.append("wifi вкл.")

    if "e" not in got:
        if re.search(r"dien[^.\n]{0,20}(gia\s*)?(nha nuoc|gia dan|evn)", low):
            got["e"] = STATE_KWH * KWH; note.append("свет по госцене")
        else:
            v, tail = _find(low, r"dien|tien dien")
            if v is not None:
                if v == 0:
                    got["e"] = 0; note.append("свет вкл.")
                elif 1500 <= v <= 8000:  # за кВт·ч (меньше — не тариф: номер, дата)
                    got["e"] = v * KWH; note.append(f"свет {v / 1000:g}к/кВт·ч")
                elif v >= 50_000:
                    got["e"] = v; note.append(f"свет {v / 1000:g}к")
    if "w" not in got and re.search(r"dien\s*,?\s*nuoc[^.\n]{0,15}(nha nuoc|gia dan)", low):
        got["w"] = 15_000 * WATER_M3; note.append("вода по госцене")
    if "w" not in got:
        v, tail = _find(low, r"nuoc|tien nuoc")
        if v is not None:
            if v == 0:
                got["w"] = 0; note.append("вода вкл.")
            elif re.match(r"\s*/\s*(khoi|m3|m³)", tail) or v < 30_000:
                got["w"] = v * WATER_M3; note.append(f"вода {v / 1000:g}к/м³")
            elif v <= 300_000:
                got["w"] = v; note.append(f"вода {v / 1000:g}к")
    if "i" not in got:
        v, _ = _find(low, r"wifi|wi-fi|internet|mang")
        if v is not None and v <= 300_000:
            got["i"] = v; note.append("wifi вкл." if v == 0 else f"wifi {v / 1000:g}к")
    other = 0
    for w in (r"rac|tien rac", r"phi dich vu|phi dv|dich vu|phi quan ly", r"gui xe|giu xe|xe may"):
        v, _ = _find(low, w)
        if v and 5_000 <= v <= 500_000:
            other += v
    if other:
        note.append(f"сборы {other / 1000:g}к")
    for k, name in (("e", "свет"), ("w", "вода"), ("i", "wifi")):
        if k not in got:
            got[k] = DEFAULT[k]; guess.append(name)
    total = int(sum(got.values()) + other)
    if guess:
        note.append("≈ " + ", ".join(guess) + " (обычно)")
    return total, " · ".join(note), bool(guess)


if __name__ == "__main__":
    T = [
        ("Phòng 2tr5, điện 3.5k/số, nước 100k/người, wifi free", 525_000 + 100_000, False),
        ("Phòng 2tr, bao điện nước, wifi miễn phí", 0, False),
        ("2tr8 điện nước giá nhà nước, wifi 50k", 375_000 + 60_000 + 50_000, False),
        ("Cho thuê phòng 3tr, điện 4k, nước 20k/khối, rác 20k", 600_000 + 80_000 + 20_000 + 100_000, True),
        ("Phòng 2tr", sum(DEFAULT.values()), True),
        ("Giá 3tr bao hết", 0, False),
        ("điện 3k5 nước 15k wifi 100k", 525_000 + 60_000 + 100_000, False),
    ]
    ok = 0
    for t, want, g in T:
        got, note, guess = extras(t)
        good = got == want and guess == g
        ok += good
        print("OK " if good else "BAD", got, want, guess, "|", note, "|", t)
    print(f"{ok}/{len(T)}")
