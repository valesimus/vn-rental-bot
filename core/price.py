# Разбор цены аренды из вьетнамского/русского текста. Формы собраны из ~2250 реальных постов (FB, Marketplace):
# "2tr5", "2tr500", "1tr800k", "2,5 triệu", "2 triệu 500 nghìn", "2 triệu rưỡi", "2tr rưỡi", "4trx/4trxx" (4 с чем-то),
# "2t5", "2500k", "2.500.000đ", "800.000đ", "3 củ", "2,5 млн". Не цена: "25m2" (площадь), "trống/trệt/trần" (слова).
# Какая сумма — аренда: рядом «giá/thuê/chỉ», «/tháng» — приоритет; рядом «cọc/điện/nước/dịch vụ/xe/wifi» — не аренда.
import re
import unicodedata

_NUM = r"(\d+(?:[.,]\d+)?)"
_TR = r"(?:tr|tri[eêệẹềếể]u|tr[eệ]u|trieu|củ|cu|млн|миллион[а-я]*|лям[а-я]*|кк|million|milion|mil)"  # кк, «3 ляма» — по-русски (03.12)  # «9 Trệu» — опечатка, тоже миллионы
_HALF = r"\s*(rưỡi|ruoi)"
# «giá»/«price» отдельным словом и до числа только связки: «Giá thuê: », «giá chỉ từ », «price: ».
# Не «Gia Lai», не «FOR RENT – HA QUANG 2» (было: «2» читалось как 2 млн — жалоба пользователя 24.11)
_GIA = (r"(?<![a-zà-ỹ])(?:giá|price|gia(?=\s*[:=]|\s+thu[eê]|\s+ph[oò]ng))(?![a-zà-ỹ])"  # «gia» без ударения — только «gia:»/«gia thue» (не «Mỹ Gia 3»)
        r"(?:\s|:|-|=|thuê|thue|phòng|phong|chỉ|chi|từ|tu|là|la|khoảng|khoang|tầm|tam|sốc|soc|còn|con)*")

# порядок важен: сначала длинные формы
_PATTERNS = [
    # 2 triệu rưỡi / 2tr rưỡi / 2 củ rưỡi -> 2.5 млн
    (re.compile(r"(\d+)\s*" + _TR + _HALF, re.I), "half"),
    # «24 - 25 triệu», «6-7tr», «10 đến 11 triệu» — вилка цены: берём нижнюю
    (re.compile(r"(?<![\d.,a-zà-ỹ])(?<![a-zà-ỹ] )" + _NUM + r"\s*(?:-|–|~|đến|den|to)\s*\d+(?:[.,]\d+)?\s*" + _TR + r"(?![a-zа-яà-ỹ])", re.I), "tr"),
    # 2 triệu 500 nghìn / 2tr500k / 2tr5 / 1tr800k
    (re.compile(r"(\d+)\s*" + _TR + r"\s*(\d{1,3})\s*(?:nghìn|ngàn|ngan|nghin|k)?(?![\d.,])", re.I), "tr_rest"),
    # 4trx / 4trxx / 4trxxx — «4 с чем-то млн», берём 4
    (re.compile(r"(\d+)\s*tr\s*x{1,3}(?![a-z])", re.I), "tr"),
    # 2,5 triệu / 2.5tr / 3 củ / 2,5 млн
    # «14triệuVNĐ» — валюта сразу после; «2,triệu» — запятая без дробной части
    (re.compile(r"(?<![\d.,])" + _NUM + r"[.,]?\s*" + _TR + r"(?!(?!vn|đ)[a-zа-яà-ỹ])", re.I), "tr"),  # и «10.TRIỆU»
    # «3xtr/tháng» — «30 с чем-то млн»
    (re.compile(r"(?<![\d.,])(\d)x\s*" + _TR + r"(?![a-zà-ỹ])", re.I), "tens"),
    # «4.xxx.xxx», «3.xxx.xxxđ», «5.xxx», «1xxx» — «N с чем-то млн»
    (re.compile(r"(?<![\d.,])(\d{1,2})[.,]?x{3}(?:[.,]?x{3})?(?![a-z\d])", re.I), "tr"),
    # «10M VND/month», «8m/tháng», «7.5M đ» — английская запись миллионов (только с валютой или «/месяц»)
    (re.compile(_NUM + r"\s*m\s*(?=vnd|đ|₫|d\b|/|per|a month|tháng|thang)", re.I), "tr"),
    # «2.5xx» / «25xxx» — 2,5 млн с чем-то (цифры спрятаны иксами)
    (re.compile(r"(?<![\d.,])(\d)[.,](\d)x{1,2}(?![a-z\d])", re.I), "tr_rest"),
    (re.compile(r"(?<![\d.,])(\d)(\d)xxx(?![a-z\d])", re.I), "tr_rest"),
    # 2t5 / 1T8 — короткая запись миллионов
    # «2t5» = 2,5 млн; но «NHÀ 1T1L», «1t2 lầu» — это этажи (1 trệt 1 lầu), не цена (от пользователя 26.11)
    (re.compile(r"(?<![\d.,])(\d{1,2})\s*[tT](\d{1,3})(?![\d.,a-zA-Zà-ỹÀ-Ỹ])(?!\s*(?:l|lầu|lau|lửng|lung|trệt)(?![a-zà-ỹ]))", re.I), "tr_rest"),
    # 2500k / 2.500k / 2500 nghìn
    (re.compile(r"(\d{1,3}(?:[.,]\d{3})*|\d+)\s*(?:k|ka|nghìn|ngàn|ngan|nghin)\b", re.I), "k"),
    # «3.800/tháng», «2.500/th» — сумма в тысячах донгов
    (re.compile(r"(?<![\d.,])(\d{1,2}[.,]\d{3})(?=\s*/\s*(?:tháng|thang|th\b))", re.I), "k"),
    # «14 000.000/tháng», «13.000000/tháng» — смешанные разделители, рядом «/», «tháng» или валюта
    (re.compile(r"(?<![\d.,])(\d{1,3}(?:[.,\s]\d{3}){2}|\d{1,2}[.,]\d{6})(?=\s*(?:đ|d(?![a-z])|vnd|vnđ|₫|/|tháng|thang))", re.I), "full"),
    # 2.500.000 / 2,500,000 (с đ/vnd или без)
    (re.compile(r"(\d{1,3}(?:[.,]\d{3}){2,})\s*(?:đ|d|vnd|vnđ|dong|đồng|₫)?", re.I), "full"),
    # 800.000đ / 2500000đ / 2 500 000 ₫
    (re.compile(r"(\d{1,3}(?:[.,\s]\d{3})+|\d{6,9})\s*(?:đ|vnd|vnđ|đồng|₫|донг[а-я]*|д(?![а-я]))", re.I), "full"),
    # ниже — короткие записи без «tr/k» (их понимают только рядом с «giá» или «/tháng»)
    # «Giá 1m5», «giá: 2m» — m = миллион (не путать с «25m2» — площадью: тут только после «giá»)
    (re.compile(_GIA + r"(\d{1,2})m(\d{1,3})?(?![\d²a-z])", re.I), "m_after_gia"),
    # «💰 6.5/tháng», «Giá: 7,5 /tháng», «Giá 18,5 / tháng» — миллионы без «tr»
    (re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)\s*/\s*(?:1\s*)?(?:tháng|thang|th\b|month|мес)", re.I), "tr"),
    # «Tiền phòng: 1250/1 tháng», «800/tháng» — в тысячах
    (re.compile(r"(?<![\d.,])([1-9]\d{2,3})\s*/\s*(?:1\s*)?(?:tháng|thang|th\b)", re.I), "k"),
    # «Giá:6.500», «giá chỉ 2,800» — в тысячах (после «giá», без «k/đ/tr» дальше)
    (re.compile(_GIA + r"(?<![\d.,])(\d{1,2}[.,]\d{3})(?![\d.,]|\s*(?:k|đ|vnd|tr|nghìn|ngàn|tỷ|ty|m2|m²))", re.I), "k"),
    # «Giá 4000», «giá: 2500» — в тысячах (4000 = 4 млн)
    (re.compile(_GIA + r"(?<![\d.,])([1-9]\d{3})(?![\d.,]|\s*(?:k|m|tr|đ|vnd|nghìn|ngàn|năm|m2|m²|tỷ|ty))", re.I), "k"),
    # «Giá phòng 2.5 bao điện nước», «Giá: 3», «giá thuê 2,8 —» — миллионы после «giá»
    (re.compile(_GIA + r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)(?![\d.,]|\s*(?:k|m|đ|vnd|tỷ|ty|tỉ|năm|người|ng\b|phòng|pn|wc|tầng|%|h\b|giờ|ngày|đêm))", re.I), "tr"),
]

# слова рядом с суммой: «это аренда» / «это не аренда»
_GOOD_BEFORE = re.compile(r"(giá|gia|thuê|thue|chỉ|chi|only|price|cost|tiền phòng|tien phong|аренда|цена)[^\d]{0,15}$", re.I)
# «15million VND/month» — валюта между суммой и «/месяц»
_GOOD_AFTER = re.compile(r"^\s*(?:vnd|vnđ|đồng|dong|đ|₫)?\s*(/|\s|per\s|a\s)?\s*(tháng|thang|th\b|1 tháng|month|mo\b|мес)", re.I)
_BAD_BEFORE = re.compile(r"(?<![a-zà-ỹđ])(cọc|coc|đặt cọc|điện|dien|nước|nuoc|dịch vụ|dich vu|dv|wifi|xe|phí|phi|rác|rac|"
                         r"gửi xe|pet|phụ thu|phu thu|fee|management|quản lý|quan ly|депозит|залог|"
                         r"gym|parking|internet|electricity|water|residence|service|deposit|cleaning|hồ bơi|ho boi|pets?|tăng|tang|thêm|them|surcharge|discount|giảm|giam|ưu đãi|uu dai|add|extra|additional|plus|доплата|доплатой|надбавка)"
                         r"(?![a-zà-ỹđ])[^\d]{0,12}$", re.I)
# «/ngày», «/đêm» — цена за сутки; без косой черты «ngay» = «прямо у» («2tr5 ngay sát đường»), это не про сутки
_BAD_AFTER = re.compile(r"^\s*(/|\s)?\s*(kwh|số|so\b|khối|khoi|m3|xe\b|ночь|сут)"
                        r"|^\s*/\s*(ngày|ngay|đêm|dem|night)"
                        r"|^\s*(?:vnd|vnđ|đ|₫)?\s*(?:/\s*(?:month|tháng|thang))?\s*(surcharge|phụ thu|phu thu|for pets|discount|giảm giá|off)",
                        re.I)  # «500,000 VND/month surcharge» — надбавка, не аренда


def _to_float(s):
    return float(s.replace(",", "."))


def _find(text):
    """Все суммы: [(start, end, донги)] в порядке появления."""
    if not text:
        return []
    found, taken = [], []
    for rx, kind in _PATTERNS:
        for m in rx.finditer(text):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in taken):
                continue
            try:
                if kind == "half":
                    val = (int(m.group(1)) + 0.5) * 1_000_000
                elif kind == "tr_rest":
                    major, rest = int(m.group(1)), m.group(2)
                    # 2tr5 = 2.5 млн, 2tr50 = 2.5, 2tr500 = 2.5, 1tr800 = 1.8
                    minor = int(rest.ljust(3, "0")) if len(rest) < 3 else int(rest)
                    val = major * 1_000_000 + minor * 1000
                elif kind == "tr":
                    val = _to_float(m.group(1)) * 1_000_000
                elif kind == "k":
                    val = int(re.sub(r"[.,]", "", m.group(1))) * 1000
                elif kind == "tens":  # «3xtr» = 30+ млн
                    val = int(m.group(1)) * 10_000_000
                elif kind == "m_after_gia":  # «1m5» = 1,5 млн
                    rest = m.group(2) or "0"
                    val = int(m.group(1)) * 1_000_000 + int(rest.ljust(3, "0")[:3]) * 1000
                else:
                    val = int(re.sub(r"[.,\s]", "", m.group(1)))
            except ValueError:
                continue
            taken.append((m.start(), m.end()))
            # начало суммы — сама цифра (у шаблонов «giá …» совпадение начинается со слова «giá»)
            found.append((m.start(1), m.end(), int(val)))
    found.sort()
    return found


def find_prices(text):
    """Все суммы в тексте (донги), в порядке появления."""
    return [v for _, _, v in _find(text)]


# «2tr5/người» — цена за человека (ở ghép): берём, только если другой цены нет
# заголовок строкой выше: «Monthly rent:\n1 person: 6,300,000», «Giá thuê:\n- 1 người: 3tr» (от пользователя 26.11)
_HEAD_ABOVE = re.compile(r"(monthly rent|rent|giá thuê|gia thue|giá|аренда в месяц|аренда|цена|стоимость)[^\n\d:]{0,25}:\s*\n"
                         r"[^\n\d]{0,25}$", re.I)
_STRONG_BEFORE = re.compile(r"(giá|gia|price|cost|tiền phòng|tien phong|цена|стоимость)[^\d]{0,15}$", re.I)
_PERSON = re.compile(r"^\s*/?\s*(người|nguoi|ngừoi|ng\b|чел)", re.I)


def rent_price(text, lo=500_000, hi=500_000_000):  # верх широкий: дорогие тоже узнаём, отсекает run.keep
    strong, good, plain, person = rent_tiers(text, lo, hi)
    return (strong or good or plain or person or [None])[0]


def rent_tiers(text, lo=500_000, hi=500_000_000):
    """-> (strong, good, plain, person) — все суммы по степени уверенности (core/price_sure.py).
    Цена аренды. Сначала суммы со словами «giá/thuê/…/tháng» рядом, потом первая подходящая,
    кроме сумм залога/электричества/воды/услуг и цен «за человека/за ночь»."""
    # «19 𝐭𝐫𝐢𝐞̣̂𝐮», «𝟓𝐭𝐫» — «жирные» символы-буквы в постах: NFKC превращает их в обычные (диакритика сохраняется)
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text or ""))
    strong, good, plain, person = [], [], [], []
    for s, e, v in _find(text):
        if not lo <= v <= hi:
            continue
        before, after = text[max(0, s - 20):s], text[e:e + 30]
        before = before.rsplit("\n", 1)[-1]  # слова с прошлой строки («…điện nước / Giá 12tr») не считаются
        bad, good_b = _BAD_BEFORE.search(before), _GOOD_BEFORE.search(before)
        if before.rstrip().endswith("+") or re.search(r"\d\s*(?:đ|k|vnd|vnđ)\s*[-–~]\s*$", before, re.I):
            continue  # «(+500,000 VND/month)» — доплата; «500.000đ-1.000.000đ» — верх вилки (низ уже разобран)
        if (bad and not (good_b and good_b.start() > bad.start())) or _BAD_AFTER.search(after):
            continue  # «nước, giá 12tr» — «giá» ближе к сумме, чем «nước»: это аренда
        if _PERSON.search(after):
            person.append(v)
            continue
        if _STRONG_BEFORE.search(before) or _GOOD_AFTER.search(after) or _HEAD_ABOVE.search(text[max(0, s - 60):s]):
            strong.append(v)  # «Giá thuê: 10.000.000», «… /tháng» — точно цена аренды
        elif _GOOD_BEFORE.search(before):
            good.append(v)  # только «thuê» рядом: «CHO THUÊ NHÀ 1T1L» — может быть и не цена
        else:
            plain.append(v)
    return strong, good, plain, person


_NOTE = re.compile(r"^Цена в поле объявления:.*$", re.M)  # пометка бота (sources/marketplace.py) — не текст объявления


def text_price(title, text):
    """Цена из описания, затем из заголовка (от пользователя: «равняться на цену из описания» — для всех источников);
    None — в тексте цены нет (тогда остаётся цена из поля сайта)."""
    body = _NOTE.sub("", text or "")
    body = re.sub(r"^\[[^\]]*\]\s*", "", body)  # «[группа]» / «[поиск FB: … 2tr]» в начале — пометка бота, не текст
    # поле Marketplace НЕ берём: нет цены в описании — «Непонятное» с подсказкой поля (от пользователя 24.11)
    return rent_price(body) or rent_price(title or "")


# «350k/đêm», «500.000đ/ngày», «400k 1 đêm», «$15/night» — цена за сутки (профиль «краткий срок»)
_NIGHT_AFTER = re.compile(r"^\s*(?:vnd|vnđ|đồng|dong|đ|₫)?\s*(?:/\s*(?:1\s*)?(?:ngày|ngay|đêm|dem|night|ночь|сутки)"
                          r"|(?:1|một|mot|per|a)?\s*(?:đêm|dem|night|ночь|сутки))", re.I)


def night_price(text, lo=100_000, hi=3_000_000):
    """Цена за ночь/сутки из текста (донги) или None."""
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text or ""))
    for s, e, v in _find(text):
        if lo <= v <= hi and _NIGHT_AFTER.search(text[e:e + 14]):
            before = text[max(0, s - 20):s].rsplit("\n", 1)[-1]
            if not _BAD_BEFORE.search(before):
                return v
    return None


_DAILY_WORDS = re.compile(r"theo ngày|theo ngay|thuê ngày|thue ngay|qua đêm|per night|посуточно", re.I)


def short_price(title, text, target=0.75):
    """Профиль «краткий срок» (от пользователя 23.11: «на краткий срок — может, смогу договориться»): цена за месяц
    из описания, если написана; иначе цена за ночь × 30 × target — сколько просить за месяц (как report/build_negotiate)."""
    body = re.sub(r"^\[[^\]]*\]\s*", "", _NOTE.sub("", text or ""))
    month = rent_price(body) or rent_price(title or "")
    night = night_price(body) or night_price(title or "")
    if month and month < 1_500_000 and not night and _DAILY_WORDS.search(f"{title} {body}"):
        night, month = month, None  # «cho thuê theo ngày … 500k» — сумма без «/đêm», но объявление посуточное
    if night and not month:
        return round(night * 30 * target / 100_000) * 100_000
    return month


if __name__ == "__main__":
    cases = {
        # по-русски (03.12)
        "Цена 6 000 000 донгов в месяц": 6_000_000, "Аренда 6кк в месяц": 6_000_000,
        "Стоимость 6 миллионов": 6_000_000, "Цена 3 ляма": 3_000_000,
        # базовые формы
        "phòng 2tr5 bao điện nước": 2_500_000,
        "Giá 2,5 triệu/tháng": 2_500_000,
        "2 triệu 500 nghìn": 2_500_000,
        "chỉ 2500k": 2_500_000,
        "giá 2.500.000đ": 2_500_000,
        "3 củ / tháng": 3_000_000,
        "1tr8": 1_800_000,
        "аренда 2,5 млн донгов": 2_500_000,
        # этажи «1T1L» — не цена; «Giá thuê» важнее «cho thuê nhà …» (26.11)
        "CHO THUÊ NHÀ 1T1L HẺM DASU\nGiá thuê: 10.000.000 VNĐ/tháng": 10_000_000,
        "cho thuê nhà 1t2 lầu, giá 8tr": 8_000_000,
        "phòng 2t5 bao điện nước": 2_500_000,
        # «add 500,000 VND/month» — доплата; заголовок «Monthly rent:» строкой выше (26.11)
        "💰 Monthly rent:\n1 person: 6,300,000 VND\n2 people: 7,300,000 VND\nFor a 3-month contract: add 500,000 VND/month": 6_300_000,
        "Аренда в месяц:\nДля 1 человека: 6 300 000 VND\nПри договоре на 3 месяца: доплата 500 000 VND/месяц": 6_300_000,
        # новые формы из реальных постов
        "phòng 1tr800k full nội thất": 1_800_000,
        "chỉ từ 4trx một tháng": 4_000_000,
        "giá 2tr rưỡi": 2_500_000,
        "Giá: 5,5 triẹu/ tháng": 5_500_000,
        "💥10.TRIỆU cho căn hộ": 10_000_000,
        "💰Giá thuê: 24 - 25 triệu TL ▪️Nhận thú cưng nhỏ : 500k  / 1 tháng": 24_000_000,
        "giá 6-7tr/tháng": 6_000_000,
        "Giá 12tr/tháng Lh": 12_000_000,
        "A1909T 15million VND/month Studio Management fee: 1.320.000/month Gym 1.000.000/month": 15_000_000,
        "ai ở ghép căn hộ 1tr7-2tr một tháng": 1_700_000,
        "điện nước giá nhà nước\nGiá 12tr/tháng": 12_000_000,
        "phí quản lý 100k, giá 9 triệu/tháng": 9_000_000,
        "cọc 1 tháng 5tr, giá thuê 6tr": 6_000_000,
        "giá 31tr /tháng": 31_000_000,
        "gần bến xe phía bắc | Giá 2,5 tr tháng bao điện nước": 2_500_000,
        "Giá: 3.800/tháng (phòng": 3_800_000,
        "Giá thuê: 2100 ka/ tháng": 2_100_000,
        "Tháng đóng :2tr5/ người. Cọc 2tr": 2_500_000,
        "Tiền phòng: 1.250.000đ/người/tháng, nước 100k/ người": 1_250_000,
        "Pet phụ thu 500k/tháng). Giá: 10,5 triệu/tháng": 10_500_000,
        "Price: 16 million VND/month\n- Management fee: 910,000 VND/month": 16_000_000,
        "2 triệu rưỡi/tháng": 2_500_000,
        "phòng 2t5 gần biển": 2_500_000,
        "giá thuê 800.000đ/tháng": 800_000,
        "2 500 000 ₫": 2_500_000,
        # выбор правильной суммы
        "cọc 1tr, giá 2tr5/tháng": 2_500_000,
        "điện 3.5k nước 100k, phòng 1.9tr": 1_900_000,
        "giá 3tr, cọc 1 tháng, điện 3.5k": 3_000_000,
        "Điện 4k, nước 120k/người, dịch vụ 100k, xe 100k. Phòng 2tr2": 2_200_000,
        "đặt cọc 2tr. phòng 2tr8": 2_800_000,
        "nước 150.000đ/người, giá phòng 2.600.000đ": 2_600_000,
        "Phòng ở ghép phòng đôi giá 2tr5 ngay sát đường minh khai": 2_500_000,
        # форматы из разбора баз 24.11 (от пользователя: «в описании всегда написана цена»)
        "Phòng này giá 1m5 Điện 4k . Nước 100k": 1_500_000,
        "Giá 4000 ( gác cao ko đụng đầu)": 4_000_000,
        "💰 6.5/tháng  📞 Liên hệ": 6_500_000,
        "Rent: 14.5 Milion VND/month": 14_500_000,
        "Giá phòng 2.5 bao điện nước": 2_500_000,
        "giá thuê 17,000,000tr/1 th Cọc 2": 17_000_000,
        "Giá sốc: Chỉ 4.xxx.xxx Thuận": 4_000_000,
        "gi.a: 2,triệu Điện 4,5k": 2_000_000,
        "Giá thuê: 14triệuVNĐ/tháng - Điện: 5.000 VNĐ/kWh": 14_000_000,
        "Quản lý :500.000 Lưu trú: 200.000 Giá 14 000.000/thang": 14_000_000,
        "💵 13.000000/tháng": 13_000_000,
        "Giá 9 Trệu/tháng": 9_000_000,
        "💰 Аренда: 12 000 000 д": 12_000_000,
        "căn 25m2, 2 người, giá 3tr": 3_000_000,
        "1-BEDROOM APARTMENT FOR RENT – HA QUANG 2": None,  # «2» — номер квартала, не цена
        "Cho thuê nhà Gia Lai 3 phòng": None,
        "CHO THUÊ STUDIO HÀ QUANG 2 – 4,5 TRIỆU/THÁNG": 4_500_000,
        "Terms: 2 months deposit (Instant 1 million VND discount for tenants)": None,
        "- Cho nuôi 🐶 nhỏ, phụ thu phí 500.000đ-1.000.000đ/tháng\n- Giá: 13tr/tháng": 13_000_000,
        "- Pets allowed (surcharge of 500,000 VND/month)": None,
        "CHO THUÊ NHÀ KĐT MỸ GIA 3 - NHA TRANG": None,
        "Small pets allowed (subject to a 500,000 VND/month surcharge)": None,
        "giá 7,8 triệu (Hợp đồng 3 tháng tăng 500k/tháng)": 7_800_000,
        "Pets allowed (+500,000 VND/month) * Rent: from 9,000,000 VND/month": 9_000_000,
        "Giá chỉ: 1.800 bao wifi": 1_800_000,
        "giá thuê: 2,8 bao điện nước": 2_800_000,
        "căn hộ 900k/ngày, tháng 6tr": 6_000_000,
        # не цена
        "phòng 25m2 trống sẵn": None,
        "không có giá": None,
        "căn 2 phòng ngủ 5m x 12m": None,
    }
    bad = 0
    for t, exp in cases.items():
        got = rent_price(t)
        ok = got == exp
        bad += not ok
        print("OK " if ok else "BAD", t, "->", got)
    print(f"ошибок: {bad} из {len(cases)}")
    raise SystemExit(bad)
