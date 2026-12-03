# Цена «точно понятна» — для профилей со strict_price (ru1, от пользователя 03.12: «бот проверял цены 100%,
# предлагал только понятные варианты»). Источник сумм — core/price.rent_tiers.
import re
import unicodedata

from core.price import _NOTE, rent_tiers


def _body(text):
    body = _NOTE.sub("", text or "")
    return re.sub(r"^\[[^\]]*\]\s*", "", body)


def why_not(title, text, p, hi=None):
    """'' — цена уверенная; иначе причина сомнения (для ревью и журнала)."""
    if p is None:
        return "нет цены"
    for src in (_body(text), title or ""):
        strong, good, plain, person = rent_tiers(src)
        if not (strong or good or plain or person):
            continue
        if strong:
            if p not in strong:
                return "цена бота не из «giá/…/tháng»"
            if hi and max(strong) > hi and min(strong) <= hi and len(set(strong)) > 1:
                return ""  # «студия 5tr, 1PN 7tr» — разные варианты, в бюджете есть
            vals = sorted(set(strong))
            if len(vals) > 1 and vals[-1] > vals[0] * 1.6:
                return "несколько разных цен рядом с «giá»"
            return ""
        if person and not (good or plain):
            return "цена за человека"
        vals = sorted(set(good + plain))
        if len(vals) == 1 and vals[0] == p:
            return ""  # одна сумма во всём тексте
        return "без слова «giá/цена», сумм несколько"
    return "нет цены"


def sure(title, text, p, hi=None):
    return not why_not(title, text, p, hi)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    from core.price import text_price
    cases = [
        ("", "Cho thuê studio Lộc Thọ, giá 5tr/tháng, cọc 1 tháng", True),
        ("", "Studio full nội thất 5.500.000đ/tháng, điện 3.5k", True),
        ("", "Căn hộ mini 4tr. Điện 4k nước 100k", True),
        ("", "Phòng 3tr, phòng lớn 6tr, phòng VIP 9tr", False),
        ("", "Giá 2tr/người", False),
        ("", "Сдаю студию у моря, цена 6 млн в месяц", True),
        ("Studio 5tr", "Studio gần biển, liên hệ 0905123456", True),
        ("", "Giá thuê: 15.500.000 VND/tháng, cọc 1", True),
        ("", "Studio 3tr5 hoặc 7tr có ban công", False),
    ]
    bad = 0
    for title, text, want in cases:
        p = text_price(title, text)
        got = sure(title, text, p)
        bad += got != want
        print("ok " if got == want else "ОШИБКА", p, why_not(title, text, p) or "уверенно", "|", text[:50])
    print("ошибок", bad)
