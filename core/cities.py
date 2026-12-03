# Настройки городов: центр, районы/места с примерными координатами, коды сайтов, запросы для поиска FB-групп.
# Город выбирается в config.json ("city"); use() делает его текущим для geo/district/источников.
# Координаты районов — примерные центры (для «~км»); точные даёт только Chotot.

CITIES = {
    "nhatrang": {
        "name": "Нячанг",
        "vn": "Nha Trang",
        "center": (12.2443, 109.1963),  # набережная Trần Phú, Tháp Trầm Hương
        "center_name": "набережная Trần Phú (Tháp Trầm Hương)",
        "bbox": (12.10, 12.40, 109.05, 109.30),
        "chotot_region": 7044,  # Khánh Hòa
        "chotot_area": "Nha Trang",  # оставляем только объявления из Нячанга
        "muaban": (33, 410),  # city_id Khánh Hòa, district_id TP. Nha Trang
        "phongtro123": "https://phongtro123.com/tinh-thanh/khanh-hoa/thanh-pho-nha-trang?orderby=moi-nhat&page={p}",
        "mp_slug": "nhatrang",
        "booking": "Nha Trang",  # facebook.com/marketplace/nhatrang/
        "broad": ["bac nha trang", "nam nha trang", "tay nha trang", "trung tam"],  # крупные районы — только если нет точнее
        # не город (от пользователя: «только Нячанг, не соседние сёла»): пригородные xã и соседние уезды
        "outside": ["vinh luong", "vinh phuong", "vinh ngoc", "vinh thanh", "vinh hiep", "vinh trung", "vinh thai",
                    "phuoc dong", "song lo", "dien khanh", "cam lam", "cam ranh", "ninh hoa", "suoi tan", "suoi cat",
                    "cam hai", "cam duc", "bai dai", "van ninh", "khanh vinh",
                    # другие города (посты из не нячангских групп)
                    "dien dien", "di an", "binh duong", "thu dau mot", "sai gon", "tp hcm", "da nang", "ha noi", "da lat"],
        # другие города: отсев, только если «Nha Trang» в тексте нет (в Нячанге есть ул. Đồng Nai и т.п.) — core/filters.is_outside
        "elsewhere": ["thuan an", "thuan giao", "ben cat", "tan uyen", "viet sing", "kcn viet huong", "thu duc", "go vap",
                      "binh thanh", "tan binh", "tan phu", "nha be", "hoc mon", "binh chanh", "long an", "dong nai",
                      "bien hoa", "vung tau", "ba ria", "quy nhon", "phan thiet", "buon ma thuot", "hoi an", "can tho",
                      "hai phong", "ho chi minh", "hcm", "saigon", r"quan \d{1,2}"],
        "group_must": ["nha trang", "khanh hoa", "нячанг"],  # название группы должно содержать
        # приметы Нячанга (жилые комплексы, улицы) — пост из поиска FB считаем нячангским (sources/fb_search._here)
        "here_words": ["hoang quan", "muong thanh", "vien trieu", "an binh tan", "hon xen", "da tuong", "ha quang",
                       "vcn", "le hong phong", "tran phu", "pham van dong", "nguyen thi minh khai", "hon chong",
                       "cho dam", "thap ba", "ponagar", "vinpearl", "scenia", "napoleon", "gold coast", "panorama nha",
                       "ocean gate", "the sang", "ct1 vinh diem", "ct2 vinh diem", "ct3 vinh diem", "ct4", "ct5", "ct6",
                       "hud", "vinh diem trung", "phuoc long", "phuoc hai", "vinh hai", "vinh hoa", "vinh truong",
                       "ngoc hiep", "phuong sai", "van thanh", "loc tho", "xuong huan", "tan lap", "le thanh ton",
                       "nguyen duc canh", "to hieu", "dang huy tru", "23/10", "2/4", "lotte", "big c", "go nha trang"],
        "central": ["loc tho", "tan lap", "van thanh", "phuoc tien", "phuoc hoa", "phuoc tan", "trung tam", "tran phu",
                    "xuong huan", "van thang", "cho dam"],
        "group_queries": ["phòng trọ nha trang", "cho thuê phòng trọ nha trang", "nhà trọ nha trang giá rẻ",
                          "cho thuê căn hộ nha trang", "căn hộ mini nha trang", "thuê nhà nha trang",
                          "ở ghép nha trang", "аренда нячанг", "nha trang apartment rent",
                          # русские группы (от пользователя 26.11)
                          "аренда квартир нячанг", "жилье нячанг", "квартиры нячанг", "нячанг аренда жилья",
                          "русские в нячанге", "недвижимость нячанг", "нячанг студия аренда", "аренда нячанг недорого"],
        # место -> (lat, lng). Ключи без диакритики, нижний регистр; длинные названия проверяются раньше коротких.
        # русские названия мест -> ключ places (от пользователя 03.12: «определял и русские объявления»)
        "aliases": {
            "винь хай": "vinh hai", "вин хай": "vinh hai", "виньхай": "vinh hai", "винхай": "vinh hai",
            "винь фуок": "vinh phuoc", "вин фуок": "vinh phuoc", "винь тхо": "vinh tho", "вин тхо": "vinh tho",
            "винь хоа": "vinh hoa", "вин хоа": "vinh hoa", "фам ван донг": "pham van dong", "хон чонг": "hon chong",
            "хончонг": "hon chong", "лок тхо": "loc tho", "локтхо": "loc tho", "тан лап": "tan lap",
            "ван тхань": "van thanh", "фуок тиен": "phuoc tien", "фуок хоа": "phuoc hoa", "фуок тан": "phuoc tan",
            "чан фу": "tran phu", "тран фу": "tran phu", "чанфу": "tran phu", "сыонг хуан": "xuong huan",
            "ван тханг": "van thang", "чо дам": "cho dam", "чодам": "cho dam", "рынок дам": "cho dam",
            "хунг выонг": "hung vuong", "хунг вуонг": "hung vuong", "нгуен тхиен тхуат": "nguyen thien thuat",
            "фуок хай": "phuoc hai", "фуок лонг": "phuoc long", "ле хонг фонг": "le hong phong",
            "винь нгуен": "vinh nguyen", "нгок хиеп": "ngoc hiep", "винь чыонг": "vinh truong",
            "центр": "trung tam", "центре": "trung tam", "city center": "trung tam", "city centre": "trung tam",
            "север": "bac nha trang", "северн": "bac nha trang",
        },
        "places": {
            "trung tam": (12.2443, 109.1963),  # «trung tâm» / «центр» без точного района
            # старые phường
            "loc tho": (12.2390, 109.1960), "tan lap": (12.2400, 109.1900), "van thang": (12.2560, 109.1890),
            "van thanh": (12.2530, 109.1920), "xuong huan": (12.2600, 109.1930), "phuong sai": (12.2540, 109.1830),
            "phuong son": (12.2560, 109.1760), "phuoc tan": (12.2430, 109.1850), "phuoc tien": (12.2470, 109.1880),
            "phuoc hoa": (12.2380, 109.1830), "phuoc long": (12.2200, 109.1880), "phuoc hai": (12.2300, 109.1850),
            "vinh nguyen": (12.2050, 109.2050), "vinh truong": (12.2150, 109.2020), "vinh hai": (12.2850, 109.1950),
            "vinh phuoc": (12.2720, 109.1940), "vinh tho": (12.2650, 109.1980), "vinh hoa": (12.3000, 109.2000),
            "ngoc hiep": (12.2700, 109.1700), "vinh phuong": (12.3050, 109.1650), "vinh ngoc": (12.2800, 109.1500),
            "vinh thanh": (12.2600, 109.1400), "vinh hiep": (12.2400, 109.1500), "vinh trung": (12.2500, 109.1200),
            "vinh thai": (12.2200, 109.1500), "phuoc dong": (12.1900, 109.1700), "vinh luong": (12.3400, 109.2000),
            # новые phường (после 2025)
            "bac nha trang": (12.2900, 109.1900), "nam nha trang": (12.2150, 109.1880), "tay nha trang": (12.2600, 109.1500),
            # места, которые часто пишут в объявлениях
            "ha quang": (12.2240, 109.1820), "vinh diem trung": (12.2450, 109.1550), "cho dam": (12.2547, 109.1907),
            "tran phu": (12.2400, 109.1965), "hon chong": (12.2750, 109.2050), "pham van dong": (12.2900, 109.2050),
            "an vien": (12.2000, 109.2100), "mai xuan thuong": (12.2560, 109.1800), "duong 23 thang 10": (12.2520, 109.1700),
            "le hong phong": (12.2330, 109.1870), "nguyen thien thuat": (12.2420, 109.1930),
            "hung vuong": (12.2380, 109.1950), "thai nguyen": (12.2470, 109.1850), "duong de": (12.2950, 109.2000),
            "phuoc long ii": (12.2200, 109.1880), "song lo": (12.2750, 109.1600),
        },
    },
    "danang": {
        "name": "Дананг",
        "vn": "Đà Nẵng",
        "center": (16.0680, 108.2230),  # мост Дракона / рынок Хан
        "center_name": "мост Дракона (рынок Хан)",
        "bbox": (15.93, 16.16, 108.10, 108.32),
        "chotot_region": 3017,  # Đà Nẵng (старая провинция, без Quảng Nam)
        "chotot_area": "",  # все районы города; Hòa Vang отсекает "outside"
        "muaban": (15, 0),
        "phongtro123": "https://phongtro123.com/tinh-thanh/da-nang?orderby=moi-nhat&page={p}",
        "booking": "Da Nang",
        "mp_slug": "danang",  # facebook.com/marketplace/<slug>/ — город Marketplace без смены настроек аккаунта
        "broad": [],
        # не город: уезд Hòa Vang и соседи, другие города
        "outside": ["hoa vang", "hoa phong", "hoa tien", "hoa chau", "hoa nhon", "hoa son", "hoa ninh", "hoa lien",
                    "hoa bac", "hoa phu", "ba na", "hoi an", "dien ban", "tam ky", "quang nam", "dien ngoc", "dien nam",
                    "nha trang", "khanh hoa", "sai gon", "tp hcm", "ha noi", "da lat", "binh duong", "quy nhon"],
        "group_must": ["da nang", "danang", "дананг"],
        "central": ["hai chau", "son tra", "my khe", "an thuong", "phuoc my", "an hai", "thach thang", "cau rong",
                    "cho han", "trung tam", "bach dang", "thanh binh", "thuan phuoc"],
        "group_queries": ["phòng trọ đà nẵng", "cho thuê phòng trọ đà nẵng", "phòng trọ giá rẻ đà nẵng",
                          "căn hộ mini đà nẵng", "cho thuê căn hộ đà nẵng", "ở ghép đà nẵng", "phòng trọ sơn trà",
                          "phòng trọ hải châu", "аренда дананг", "da nang apartment rent"],
        "search_queries": ["phòng trọ đà nẵng", "cho thuê phòng đà nẵng", "căn hộ mini đà nẵng",
                           "phòng trọ giá rẻ đà nẵng", "ở ghép đà nẵng", "cho thuê phòng trọ đà nẵng 2tr"],
        "places": {
            # районы (quận) и крупные phường
            "hai chau": (16.0600, 108.2150), "thanh khe": (16.0650, 108.1880), "son tra": (16.0800, 108.2400),
            "ngu hanh son": (16.0000, 108.2550), "lien chieu": (16.0750, 108.1500), "cam le": (16.0150, 108.2000),
            "hoa khanh": (16.0700, 108.1550), "hoa minh": (16.0650, 108.1680), "hoa xuan": (15.9950, 108.2200),
            "khue trung": (16.0270, 108.2120), "hoa cuong": (16.0350, 108.2170), "hoa thuan": (16.0550, 108.2100),
            "thac gian": (16.0640, 108.2050), "thanh binh": (16.0740, 108.2150), "chinh gian": (16.0640, 108.1990),
            "an khe": (16.0600, 108.1850), "thuan phuoc": (16.0820, 108.2180), "thach thang": (16.0760, 108.2200),
            "hai chau 1": (16.0700, 108.2210), "binh hien": (16.0560, 108.2190), "hoa thuan tay": (16.0500, 108.2070),
            "an hai bac": (16.0750, 108.2350), "an hai": (16.0700, 108.2350), "phuoc my": (16.0650, 108.2450),
            "man thai": (16.0870, 108.2470), "tho quang": (16.1000, 108.2500), "my an": (16.0450, 108.2450),
            "khue my": (16.0200, 108.2500), "hoa hai": (15.9850, 108.2620), "hoa quy": (15.9900, 108.2350),
            # места, которые часто пишут
            "my khe": (16.0600, 108.2470), "an thuong": (16.0510, 108.2460), "cau rong": (16.0610, 108.2270),
            "cho han": (16.0685, 108.2240), "bach dang": (16.0700, 108.2240), "nguyen van linh": (16.0600, 108.2100),
            "vo nguyen giap": (16.0600, 108.2470), "duy tan": (16.0490, 108.2150), "ho nghinh": (16.0650, 108.2420),
            "ngo quyen": (16.0700, 108.2380), "le duan": (16.0700, 108.2150), "dien bien phu": (16.0660, 108.1900),
            "ton duc thang": (16.0700, 108.1600), "nguyen tat thanh": (16.0800, 108.1900),
        },
    },
    "hcm": {
        "name": "Хошимин",
        "center": (10.7721, 106.6983),
        "center_name": "рынок Бен Тхань (Quận 1)",
        "bbox": (10.30, 11.30, 106.30, 107.10),
        "chotot_region": 13000,
        "chotot_area": "",
        "muaban": (59, 0),  # TP.HCM (не проверено)
        "phongtro123": "https://phongtro123.com/tinh-thanh/ho-chi-minh?orderby=moi-nhat&page={p}",
        "group_must": ["hcm", "ho chi minh", "sai gon", "saigon", "quan", "go vap", "binh thanh", "thu duc", "tan binh"],
        "central": ["quan 1", "quan 3", "quan 4", "quan 5", "quan 10", "q1", "q3", "q4", "q5", "q10", "phu nhuan",
                    "binh thanh", "trung tam"],
        "group_queries": ["phòng trọ hcm", "phòng trọ giá rẻ tphcm", "cho thuê phòng trọ sài gòn", "phòng trọ gò vấp",
                          "phòng trọ bình thạnh", "phòng trọ tân bình", "phòng trọ quận 1 quận 3"],
        "places": {
            "quan 1": (10.7756, 106.7004), "quan 3": (10.7840, 106.6844), "quan 4": (10.7579, 106.7013),
            "quan 5": (10.7540, 106.6634), "quan 6": (10.7480, 106.6350), "quan 7": (10.7340, 106.7220),
            "quan 8": (10.7240, 106.6280), "quan 10": (10.7730, 106.6680), "quan 11": (10.7630, 106.6430),
            "quan 12": (10.8670, 106.6540), "quan 2": (10.7870, 106.7500), "quan 9": (10.8400, 106.8100),
            "binh thanh": (10.8100, 106.7090), "go vap": (10.8380, 106.6650), "phu nhuan": (10.8000, 106.6800),
            "tan binh": (10.8010, 106.6520), "tan phu": (10.7900, 106.6280), "binh tan": (10.7650, 106.6030),
            "thu duc": (10.8500, 106.7600), "nha be": (10.6950, 106.7400), "binh chanh": (10.6900, 106.5900),
            "hoc mon": (10.8860, 106.5920), "cu chi": (10.9730, 106.4930),
        },
    },
}

CURRENT = dict(CITIES["nhatrang"], key="nhatrang")


def use(key):
    """Сделать город текущим. Возвращает его настройки."""
    global CURRENT
    CURRENT = dict(CITIES[key], key=key)
    return CURRENT
