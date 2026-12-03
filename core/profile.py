# Профили поиска: "" — основной (комната до 3 млн), "2pn" и др. — config.json "profiles".
# Профиль меняет цены/источники/запросы и пишет в свою базу (listings_<город>_<профиль>.db) и страницу (listings_<профиль>.html).
import re

NAME = ""
CFG = {}  # настройки текущего профиля (без основных)


def apply(cfg, name):
    """Вернуть cfg с настройками профиля поверх основных, сделать профиль текущим и включить его город
    (профиль может быть другого города: "city", напр. Нячанг — от пользователя)."""
    global NAME, CFG
    from core import cities
    NAME = name or ""
    CFG = cfg["profiles"][NAME] if NAME else {}
    cities.use(CFG.get("city") or cfg["city"])
    return {**cfg, **CFG} if NAME else cfg


def suffix():
    """Окончание имени страницы: listings<suffix>.html."""
    return f"_{NAME}" if NAME else ""


def db_suffix():
    """Окончание имени базы: data/listings_<город><db_suffix>.db ("db_suffix" профиля, иначе как у страницы)."""
    return CFG.get("db_suffix", suffix())


# число спален из текста: «2pn», «2 phòng ngủ», «2 bedroom», «2BR», «2 спальни», «2 phòng» (рядом с căn hộ)
_ROOMS = re.compile(r"(?<!\d)([1-5])\s*-?\s*(?:pn\b|phong ngu|phòng ngủ|bedrooms?|beds?\b|br\b|спальн|комнатн)", re.I)


def rooms(ad):
    """Число спален: поле источника (Chotot, Muaban) или из заголовка/текста; None — не понять."""
    if ad.get("rooms"):
        return int(ad["rooms"])
    m = _ROOMS.search(f"{ad.get('title', '')} {(ad.get('text') or '')[:400]}")
    return int(m.group(1)) if m else None


if __name__ == "__main__":
    for t, want in [("Cho thuê căn hộ 2PN full nội thất", 2), ("Căn hộ 2 phòng ngủ 1 phòng tắm", 2),
                    ("2 Beds 1 Bath Apartment", 2), ("studio 1pn", 1), ("Сдаю 2-комнатную", 2),
                    ("2 спальни у моря", 2), ("phòng trọ 20m2", None), ("3BR house", 3)]:
        got = rooms({"title": t})
        print("ok " if got == want else "ОШИБКА", t, got)
