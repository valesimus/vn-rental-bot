# Расстояние до центра текущего города (core/cities.py). Точные координаты — если сайт их дал (Chotot),
# иначе — примерный центр района/места, найденного в тексте (core/district.py).
import math

from core import cities
from core.district import district_key


def km(lat, lng):
    c = cities.CURRENT["center"]
    la1, lo1, la2, lo2 = map(math.radians, (c[0], c[1], lat, lng))
    a = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def point(lat=None, lng=None, *texts):
    """(lat, lng, точно ли) для карты: координаты сайта или центр места из текста; не нашли — (None, None, False)."""
    b = cities.CURRENT["bbox"]
    if lat and lng and b[0] < lat < b[1] and b[2] < lng < b[3]:
        return lat, lng, True
    for t in texts:
        k = district_key(t or "")
        if k:
            return (*cities.CURRENT["places"][k], False)
    return None, None, False


def to_center(lat=None, lng=None, *texts):
    """(км до центра, точно ли). Без координат — по месту из текстов; не нашли — (None, False)."""
    b = cities.CURRENT["bbox"]
    if lat and lng and b[0] < lat < b[1] and b[2] < lng < b[3]:
        return round(km(lat, lng), 1), True
    for t in texts:
        k = district_key(t or "")
        if k:
            return round(km(*cities.CURRENT["places"][k]), 1), False
    return None, False
