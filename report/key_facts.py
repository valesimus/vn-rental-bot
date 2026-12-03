# Ключевое из объявления — коротко по-русски (от пользователя 03.12: «объявления с ключевым переводом»).
# Вход — вьетнамский/английский/русский текст; выход — список меток для карточки сайта ru1.
# Залог и «свободно с» — core/terms.py, коммуналка — core/utilities.py.
import re

from core.district import plain
from core.profile import rooms

_RULES = [  # (регэксп по тексту без диакритики, метка)
    (r"full noi that|day du noi that|full do|noi that day du|fully furnished|full furniture|полностью мебл|с мебелью", "мебель полностью"),
    (r"noi that co ban|co ban noi that|basic furni|частично мебл", "базовая мебель"),
    (r"(khong|ko) noi that|phong trong tron|unfurnished|без мебели", "без мебели"),
    (r"bep rieng|bep nau rieng|bep\W+giat rieng|private kitchen|своя кухня|кухня", "своя кухня"),
    (r"may giat rieng|giat rieng|private washing|своя стиральн", "своя стиральная машина"),
    (r"may giat chung|shared washing|общая стиральн", "общая стиральная машина"),
    (r"ban cong|balcony|балкон", "балкон"),
    (r"cua so|window|окно", "окно"),
    (r"thang may|elevator|lift|лифт", "лифт"),
    (r"thang bo", "без лифта"),
    (r"view bien|huong bien|sea view|вид на море", "вид на море"),
    (r"ho boi|be boi|pool|бассейн", "бассейн"),
    (r"(khong|ko) (nhan )?(thu cung|pet|vat nuoi)|no pets?|без животных", "без животных"),
    (r"(nhan|cho|ok|duoc) (nuoi )?(thu cung|pet|cho meo)|pets? (ok|allowed)|можно с животными", "можно с животными"),
    (r"gio giac tu do|tu do gio giac|khong chung chu|ko chung chu|free time", "свободный вход, без хозяина"),
    (r"(dieu hoa|may lanh|air ?con|кондиционер)", "кондиционер"),
    (r"wifi|internet", "wi-fi"),
    (r"cho de xe|bai do xe|parking|парковк", "парковка"),
]


def _area(low):
    m = (re.search(r"(?<![\d.])(\d{2,3}(?:[.,]\d)?)\s*(?:m2|m²|кв\.?\s*м|sqm)", low)  # «cách biển 300m» — не площадь
         or re.search(r"(?:dien tich|dt|area|площадь)\s*:?\s*(\d{2,3}(?:[.,]\d)?)\s*m", low))
    return f"{m.group(1).replace(',', '.')} м²" if m else ""


def _floor(low):
    m = re.search(r"(?:tang|tầng|floor|этаж)\s*(\d{1,2})(?!\d)", low) or re.search(r"(\d{1,2})\s*(?:этаж|floor)", low)
    return f"{m.group(1)} этаж" if m else ""


def _sea(low):
    m = re.search(r"(?:cach|gan) bien\s*(\d{2,4})\s*(m|km)\b|(\d{2,4})\s*(m|km) (?:to|ra|toi) (?:the )?bien|до моря\s*(\d{2,4})\s*(м|км)", low)
    if not m:
        return ""
    g = [x for x in m.groups() if x]
    return f"до моря {g[0]} {'км' if g[1] in ('km', 'км') else 'м'}"


def _term(low):
    m = re.search(r"(?:hd|hop dong|thue toi thieu|toi thieu)\s*:?\s*(\d{1,2})\s*(thang|th\b|nam)", low)
    if not m:
        return ""
    return f"договор от {m.group(1)} {'лет' if m.group(2) == 'nam' else 'мес.'}"


def kind(ad):
    """Тип по-русски: студия / 1 спальня / 2+ спальни / комната / дом / '' (core/kinds.py)."""
    from core.kinds import LABELS, detect
    return LABELS.get(detect(ad), "")


def facts(ad):
    """-> ['студия', '35 м²', '3 этаж', 'мебель полностью', …] без повторов, по-русски."""
    from core.terms import available, deposit
    from core.utilities import extras
    text = ad.get("text") or ""
    low = plain(f"{ad.get('title', '')} {text}")
    out = [kind(ad), _area(low), _floor(low), _sea(low)]
    for rx, label in _RULES:
        if re.search(r"(?<![a-z])(?:" + rx + r")", low):
            out.append(label)
    if "без мебели" in out:
        out = [x for x in out if x not in ("мебель полностью", "базовая мебель")]
    if "лифт" in out and "без лифта" in out:  # «thang máy + thang bộ» — лифт есть
        out.remove("без лифта")
    if "без животных" in out and "можно с животными" in out:
        out.remove("можно с животными")
    out += [_term(low), deposit(text), available(text)]
    try:
        add, note, guess = extras(text)
        if add and not guess:  # оценку «обычно» не показываем — только написанное в объявлении
            out.append(f"коммуналка ≈ {add / 1000:.0f} тыс./мес ({note})")
    except Exception:
        pass
    return list(dict.fromkeys(x for x in out if x))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    from core import cities
    cities.use("nhatrang")
    for t in [
        "Cho thuê căn hộ VCN Phước Long 1, Diện tích: 60 m², Bếp - giặt riêng, Tầng 3 - thang bộ, Giá thuê: 15.500.000 VND/tháng, Cọc 1 - Thanh toán 1, HĐ: 3 tháng, Không nhận thú cưng, Điện: 4.500 VND/kWh",
        "Studio full nội thất Lộc Thọ, cách biển 300m, có ban công, cửa sổ, thang máy, máy giặt chung, giá 6tr/tháng, cọc 1 tháng",
        "Сдаю студию 30 кв м в центре, 5 этаж, балкон, вид на море, кондиционер, 6 млн в месяц",
    ]:
        print(facts({"title": "", "text": t}))
