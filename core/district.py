# Район/место текущего города (core/cities.py) из свободного текста поста. Сравнение без диакритики:
# «Phước Hải», «phuoc hai», «P. Phước Hải» — одно и то же. Для HCM понимает «Q.7», «quận 10».
import re
import unicodedata

from core import cities

_Q = re.compile(r"\b(?:q|quan)\.?\s?(\d{1,2})\b")


def plain(text):
    """Нижний регистр без диакритики: 'Phước Hải' -> 'phuoc hai'."""
    # NFKC: «жирные» буквы-символы из постов (𝐍𝐇𝐀̀, 𝟒.𝟏𝟓 𝐓Ỷ) -> обычные
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", text or "").lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def district_key(text):
    """Ключ места из cities.CURRENT['places'] или ''."""
    low = plain(text)
    places = cities.CURRENT["places"]
    m = _Q.search(low)
    if m and f"quan {int(m.group(1))}" in places:
        return f"quan {int(m.group(1))}"
    broad = set(cities.CURRENT.get("broad", []))
    # русские названия (cities «aliases»): точные места раньше «центр»/«север»
    al = cities.CURRENT.get("aliases", {})
    for name in sorted(al, key=lambda n: (al[n] in broad or al[n] == "trung tam", -len(n))):
        if re.search(r"(?<![a-zа-я])" + re.escape(plain(name)), low):
            hit = al[name]
            if hit not in broad and hit != "trung tam":
                return hit
            break
    else:
        hit = ""
    # сначала конкретные места (длинные раньше коротких: «phuoc long ii» до «phuoc long»), крупные районы — в конце
    for key in sorted(places, key=lambda k: (k in broad, -len(k))):
        if re.search(r"(?<![a-z])" + re.escape(key) + r"(?![a-z])", low):
            return key
    return hit


def district(text):
    """Читаемое название места для карточки: 'Phuoc Hai' / 'Quan 7' или ''."""
    k = district_key(text)
    return k.title() if k else ""
