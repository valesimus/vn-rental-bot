# Общий отсев «не то» (от пользователя: только комнаты/студии/квартиры, без домов, офисов и коммерции):
# дома целиком и виллы, помещения под бизнес и офисы, земля/продажа, посуточно, «ищу жильё».
# Применяется при сохранении (run.keep) и при сборке страницы (report/build_html.py) — так чистится и то, что уже в базе.
import re

from core.district import plain

# дом целиком — «мусор» для поиска комнаты, но нужен профилю «2+ спальни» (config profiles.2pn.houses)
_HOUSE_PART = (r"nha nguyen can|nguyen can|nha rieng|nha vuon|biet thu|villa|can nha|nha \d+ tang|nha \d+ lau|nha pho|"
               r"cho thue nha(?! tro)|thue nha(?! tro)|house for rent|whole house|"
               r"mat tien|")  # «mặt tiền» — дом у улицы: для комнаты мусор, для профиля 2pn — дом
# под бизнес, офисы, склады — мусор для жилья, но нужен профилю «большое» (config profiles.big.big_ok)
_BIZ_PART = r"mat bang|mb rieng|shophouse|shop house|kinh doanh|van phong|office|kho xuong|nha xuong|nha kho|kiot|ki ot|"
_JUNK = re.compile(
    r"(?<![a-z])(" +
    # дома целиком, виллы («nhà trọ» — это комнаты, его НЕ трогаем)
    _HOUSE_PART +
    # под бизнес, офисы, склады
    _BIZ_PART +
    # продажа, земля
    r"ban nha|ban dat|ban can|ban gap|can ban|ban toa|ban hem|ban chung cu|ban nhanh|ban lo|toa can ho|dat nen|dat dan|lo dat|xay dung can ho|sang nhuong|for sale|"
    # реклама в группах аренды: интернет, перевозки, мебель/декор
    r"lap wifi|lap mang|lap dat wifi|lap dat internet|tang camera|tang 1 camera|tang ngay 01 camera|van tai|van chuyen|xe tai|don nha|don tro|chuyen tro|cho hang hoa|hoc tieng anh|tieng anh giao tiep|thiet ke thi cong|thi cong tron goi|don dep|ve sinh nha|ve sinh theo gio|cam do|lam nail|chuyen nha|thoi han thue dat|may giat inverter|стиральная машина|ban tron goi|"
    r"chuyen cho hang|ban do decor|guong decor|ipad|iphone|fpt shop|"
    # посуточно
    r"thue ngay|theo ngay|qua dem|per night|"
    # ищут жильё
    r"tim tro|tim phong|tim nha|tim can ho|tim gap|hen ho|kiem tro|kiem phong|can thue|can tim|muon thue|muon kiem|"
    r"(?:dang|minh|em|toi) can (?:1 |mot )?(?:studio|phong|can ho|can|nha|cho o)"
    r")(?![a-z])|\d+[.,]?\d*\s*t\.?\s?y(?![a-z])|\d+\s*ty\d|\d[.,]x+\s*ty(?![a-z])|посуточно|по суткам|\bдом\b|вилл|офис")

_JUNK_NO_HOUSE = re.compile(_JUNK.pattern.replace(_HOUSE_PART, "").replace(r"|\bдом\b", ""))
_JUNK_BIG = re.compile(_JUNK_NO_HOUSE.pattern.replace(_BIZ_PART, "").replace("|офис", ""))  # склады/помещения — не мусор


_DAILY_PART = r"thue ngay|theo ngay|qua dem|per night|"
# профиль «краткий срок»: посуточное — не мусор, дома (homestay целиком) тоже
_JUNK_SHORT = re.compile(_JUNK_NO_HOUSE.pattern.replace(_DAILY_PART, "").replace("|посуточно|по суткам", ""))


# «đã cho thuê», «hết phòng», «đã có người thuê», «đã cọc», «rented», «сдано» — хозяин дописал, что занято
_TAKEN = re.compile(r"(?<![a-z])(da cho thue|da duoc thue|da thue roi|het phong|da het phong|da co nguoi (thue|o|coc)|"
                    r"da co khach|da coc|da chot|da full|full phong|rented|no longer available|sold out)(?![a-z])|сдано|уже сдан")


# «Непонятное» (цены в тексте нет): показываем, только если это явно предложение аренды и текст не обрезан на «…»
# (от пользователя 24.11: «в непонятное — только где реально нет цены»; уборка/мебель/статьи — мимо)
_OFFER = re.compile(r"(?<![a-z])(cho thue|con phong|con trong|con can|trong phong|phong trong|trong san|can trong|"
                    r"pass phong|pass lai|nhuong lai|sang lai phong|for rent|for lease)(?![a-z])|сдаю|сдаётся|сдается|аренд")


def unclear_ok(title, text):
    if re.match(r"^\[[^\]]*ответ на «ищу»\]", text or ""):
        return True  # комментарий-ответ под «ищу жильё» с телефоном (sources/fb_comments.py) — это предложение
    body = re.sub(r"^\[[^\]]*\]\s*", "", text or "")
    if body.rstrip().endswith("…") and len(body) < 400:
        return False  # пост обрезан в ленте — цена ниже «…»; следующий проход дочитает (facebook.complete)
    return bool(_OFFER.search(plain(f"{title} {body}"[:600])))


# посуточно / по неделям — профиль «краткий срок» берёт только такие (от пользователя 23.11)
_DAILY_RX = re.compile(r"(?<![a-z])(thue ngay|theo ngay|ngay dem|qua dem|theo tuan|thue tuan|ngan han|per night|"
                       r"short term|nightly|weekly)(?![a-z])|/\s*(ngay|dem|tuan|night|week)(?![a-z])|посуточно|по суткам|"
                       r"на неделю|краткосроч")


def is_daily(*texts):
    return bool(_DAILY_RX.search(plain(" ".join(t or "" for t in texts))))


def is_junk(*texts, houses_ok=False, big_ok=False, daily_ok=False):
    """True — не аренда комнаты/квартиры (дом, бизнес, продажа, посуточно, «ищу»). Смотрит начало текста.
    houses_ok — дома целиком не мусор (профиль «2+ спальни»); big_ok — ещё и склады/помещения (профиль «большое»);
    daily_ok — посуточное не мусор (профиль «краткий срок»)."""
    low = plain(" ".join(t or "" for t in texts)[:400])
    if _TAKEN.search(low):
        return True  # уже сдано (от пользователя 24.11: «пока искали — уже сдали»)
    if _SALE_HINT.search(low) or _ASK.match(plain(texts[-1] or "")):
        return True  # продажа без слова «bán»; короткий вопрос «có nhà … 4tr ko ạ» (ревью 03.12)
    rx = _JUNK_SHORT if daily_ok else _JUNK_BIG if big_ok else _JUNK_NO_HOUSE if houses_ok else _JUNK
    return bool(rx.search(low))


_SALE_HINT = re.compile(r"(?<![a-z])(tiem nang tang gia|tang gia cao)(?![a-z])")
_ASK = re.compile(r"^\W*(?:\[[^\]]*\]\s*)?(?:ai |anh chi |cho (?:em|minh) hoi )?co (?:nha|phong|can|studio|can ho)[^\n]{0,60}(?:khong|ko|k)\W*(?:a|ạ)?\W*$")


def is_outside(*texts):
    """True — объявление из пригорода/соседнего уезда (core/cities.py «outside») или из «xã» (сельская община)."""
    from core import cities
    raw = " ".join(t or "" for t in texts)
    low = plain(raw)
    if "vinh diem trung" in low or "tay nha trang" in low:
        return is_elsewhere(*texts)  # KĐT Vĩnh Điềm Trung (бывш. xã Vĩnh Hiệp/Vĩnh Trung) — теперь Tây Nha Trang, город
    if re.search(r"(?<![a-zà-ỹ])(xã|thôn)\s", raw.lower()):  # сельская община / деревня — пригород
        return True
    if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low) for w in cities.CURRENT.get("outside", [])):
        return True
    return is_elsewhere(*texts)


def is_elsewhere(*texts):
    """True — объявление из другого города (Хошимин, Бинь Зыонг, Донгнай, Куинён…). Действует и для профиля «большое»
    (outside_ok пропускает только пригороды). От пользователя 24.11: прислали комнату в Thuận An вместо Нячанга."""
    from core import cities
    raw = " ".join(t or "" for t in texts)
    low = plain(raw)
    # другой город (Thuận An, Biên Hòa, Quy Nhơn…) и ни слова про свой город — пост из чужой группы/поиска
    own = plain(re.sub(r"\[[^\]]*\]", "", raw))  # «[поиск FB: … nha trang]» — пометка бота, не текст
    if cities.CURRENT.get("group_must") and any(w in own for w in cities.CURRENT["group_must"]):
        return False
    return any(re.search(r"(?<![a-z])(?:" + w + r")(?![a-z\d])", low) for w in cities.CURRENT.get("elsewhere", []))


# «Интересное» (от пользователя 24.11): у человека есть комната/квартира и он ищет соседа — «tìm bạn ở ghép», «share phòng»
_ROOMMATE = re.compile(r"(?<![a-z])(tim (them )?(1 |mot |2 )?(ban|nguoi|bn|ng)( nam| nu)? (o )?ghep|"
                       r"can (them )?(1 |mot |2 )?(ban|nguoi|bn|ng)( nam| nu)? (o )?ghep|tuyen (ban|nguoi) o ghep|"
                       r"tim (ban|nguoi) o cung|ai can (nguoi )?o ghep|share phong|pass phong|nhuong phong|ghep phong|"
                       r"tim roommate|roommate)(?![a-z])|соседа|подселени")


def is_roommate(*texts):
    """True — сдают место в своей комнате/квартире: ищут соседа (ở ghép). Не «ищу, где жить»."""
    return bool(_ROOMMATE.search(plain(" ".join(t or "" for t in texts)[:500])))


_PHONE = re.compile(r"(?<!\d)(0\d{2,3})[\s.\-]?(\d{3})[\s.\-]?(\d{3,4})(?!\d)")


def phone(text):
    """Первый вьетнамский номер телефона из текста ('0905 123 456' -> '0905123456') или ''."""
    m = _PHONE.search(text or "")
    return "".join(m.groups()) if m else ""


# «большое»: склад/ангар/цех/помещение или площадь от min_m2 (профиль big, от пользователя: «ангары, что-то супер большое»)
_BIG_WORDS = re.compile(r"(?<![a-z])(kho|xuong|kho bai|nha xuong|kho xuong|warehouse|hangar|factory|workshop|bai dat|"
                        r"dat trong|mat bang rong|san rong|ангар|склад|цех)(?![a-z])")
# только площадь («m2», «m²»); просто «m» — это расстояние («cách biển 200m»), не берём
_M2 = re.compile(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{3})+|\d{2,5})(?:[.,]\d{1,2})?\s*(?:m2|m²|м2|met vuong|sqm|square)")


def area(*texts):
    """Наибольшая площадь из текста, м² (200 m2, 1.000m², 10x20 → 200); None — не найдено."""
    low = plain(" ".join(t or "" for t in texts))
    vals = [int(re.sub(r"[.,]", "", m.group(1))) for m in _M2.finditer(low)]
    vals += [int(a) * int(b) for a, b in re.findall(r"(?<!\d)(\d{1,3})\s*[x*]\s*(\d{1,3})(?!\d)", low)]
    vals = [v for v in vals if 20 <= v <= 100_000]
    return max(vals) if vals else None


def is_big(ad, min_m2):
    """Подходит профилю «большое»: слова склад/ангар/цех или площадь ≥ min_m2 (поле сайта или текст)."""
    text = f"{ad.get('title', '')} {ad.get('text', '')}"
    if _BIG_WORDS.search(plain(text[:600])):
        return True
    m2 = ad.get("area_m2") or area(text)
    return bool(m2 and m2 >= min_m2)
