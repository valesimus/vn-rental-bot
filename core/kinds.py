# Тип жилья объявления (для фильтра «под себя» в приложении, от пользователя 03.12): комната / студия / 1 спальня /
# 2+ спальни / дом. Не понять — '' (строгий фильтр такое не берёт).
import re

from core.district import plain

LABELS = {"room": "комната", "studio": "студия", "1br": "1 спальня", "2br": "2+ спальни", "house": "дом"}
_RX = {
    "house": r"nha nguyen can|nguyen can|nha rieng|nha cap 4|nha pho|biet thu|villa|whole house|дом целиком|\bдом\b|вилл",
    "2br": r"[2-6] ?pn|[2-6] phong ngu|[2-6] bedrooms?|[2-6] ?br\b|[2-6] спальн|двухкомнат|трехкомнат|трёхкомнат|[2-4]-комн",
    "1br": r"1 ?pn|1 phong ngu|1 ngu\b|1 bedroom|1 ?br\b|1 спальн|1-спальн|однушк|однокомнат|1-комн|1 комн",
    "studio": r"studio|stu\b|can ho mini|chung cu mini|ccmn|chdv|can ho dich vu|duplex|студи",
    "room": r"phong tro|nha tro|phong khep kin|cho thue phong|phong cho thue|ktx|o ghep|share phong|комнат[ау]|подселен",
}


def detect(ad):
    """-> 'house' | '2br' | '1br' | 'studio' | 'room' | ''. Порядок важен: «studio 1PN» — 1 спальня, «phòng trọ» в
    тексте про дом целиком — дом."""
    from core.profile import rooms
    low = plain(f"{ad.get('title') or ''} {(ad.get('text') or '')[:600]}")
    n = rooms(ad)
    if re.search(r"(?<![a-zа-я])(?:" + _RX["house"] + ")", low):
        return "house"
    if (n and n >= 2) or re.search(r"(?<![a-zа-я0-9])(?:" + _RX["2br"] + ")", low):
        return "2br"
    for k in ("1br", "studio", "room"):
        if re.search(r"(?<![a-zа-я0-9])(?:" + _RX[k] + ")", low):
            return k
    return ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for t, want in [("Cho thuê studio full nội thất Lộc Thọ", "studio"), ("Căn hộ 1PN Phạm Văn Đồng", "1br"),
                    ("Căn hộ 2 phòng ngủ gần biển", "2br"), ("Cho thuê nhà nguyên căn 3PN", "house"),
                    ("Phòng trọ khép kín 20m2", "room"), ("Сдаю студию у моря", "studio"),
                    ("Однокомнатная квартира в центре", "1br"), ("Căn hộ view biển", "")]:
        got = detect({"title": t, "text": ""})
        print("ok " if got == want else "ОШИБКА", got, "|", t)
