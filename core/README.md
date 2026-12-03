# core — общие утилиты
- `cities.py` — настройки городов (nhatrang, hcm): центр, места с координатами, регион Chotot, запросы групп; `use(key)`
- `price.py` — `rent_price(text)`: цена из текста (2tr5, 2,5 triệu, 2500k, 2,5 млн…). Самотест: `python -m core.price`
- `utilities.py` — `extras(text)`: коммуналка ₫/мес + пометка (свет/вода/wifi, иначе типично). Самотест: `python -m core.utilities`
- `district.py` — `district(text)`: место города из текста, без учёта диакритики; `plain()` — текст без диакритики
- `geo.py` — `to_center(lat, lng, *texts)`: км до центра города (точно по координатам или по месту из текста)
- `store.py` — SQLite `data/listings_<город>.db`: `save()` с дедупом, `recent(days)`
- `http.py` — `get()`, `get_json()` на urllib
