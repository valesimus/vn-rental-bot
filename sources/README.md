# sources — один файл = один источник
`fetch(cfg) -> list[dict]`: id, source, url, title, price, district, area_m2, image, text, posted_at (unix), lat/lng (если есть).
Город — `core/cities.py` (`cities.CURRENT`).
- `chotot.py` — API Chotot: cg=1000 (вся аренда), st=u (только «сдаю»), регион/город из cities; координаты есть
- `facebook.py` — группы из `fb_groups_<город>.txt`, по 40 за проход по кругу; `discover_groups()` — поиск групп города
- `marketplace.py` — Marketplace «Аренда» + поиск `mp_queries`; город/радиус — из настроек Marketplace в аккаунте; цену «9 000 ₫» считает как 9 млн
- `batdongsan.py` — batdongsan.com.vn через Chrome (профиль bds_profile/; без браузера 403, частые запросы — проверка Cloudflare)
- `sites.py` — общий коннектор: сайт = адрес списка + CSS карточки (thuviennhadat, phongtro123); добавить сайт — строка в SITES
- `guland.py` — guland.vn: комнаты, квартиры, дома Нячанга, карточки в HTML (цена, площадь, «N giờ trước»)
- `fb_comments.py` — предложения в комментариях к постам «ищу» (вызывает facebook.py)
- `muaban.py` — открытый API muaban.net, вся аренда города, фильтр цены в API, есть дата
- `phongtro123.py` — выключен для Нячанга (только старые объявления)
- `login.py` — вход в Facebook перед поиском; `browser.py` — Chrome с профилем `fb_profile/`; `fb_text.py` — разбор текста поста
Убраны по опыту: TikTok (капча, цена почти не пишется), Mogi (в Нячанге ничего до 3 млн).
