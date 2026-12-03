# Условия из текста объявления (совет друга пользователя 24.11: «выделять залог и подтверждено ли наличие»):
# залог (cọc) и когда свободно (trống sẵn / trống từ 5/12). Коммуналка — core/utilities.py.
import re

from core.district import plain
from core.price import rent_price


def deposit(text):
    """'залог 1 мес.' / 'залог 3 млн' / 'без залога' / '' — не написано."""
    low = plain(text or "")
    if re.search(r"(?<![a-z])(khong|ko|k|mien|free)\s*(can\s*)?(dat\s*)?coc(?![a-z])", low):
        return "без залога"
    m = re.search(r"(?<![a-z])(?:dat\s*)?coc\s*:?\s*(\d)\s*(?:thang|th\b|t\b|dong|tt|,|\s|$)", low)
    if m:
        return f"залог {m.group(1)} мес."
    m = re.search(r"(?<![a-z])(?:dat\s*)?coc\s*:?\s*([^\n.;]{0,20})", low)
    if m:
        v = rent_price("giá " + m.group(1), lo=200_000)
        if v:
            return f"залог {v / 1e6:g} млн"
    return ""


def available(text):
    """'свободно сейчас' / 'свободно с 5/12' / '' — не написано."""
    low = plain(text or "")
    m = re.search(r"(?:trong|nhan nha|don vao|vao o)\s*(?:tu|ngay|tu ngay)?\s*(?:ngay\s*)?(\d{1,2}\s*/\s*\d{1,2})", low) \
        or re.search(r"(?:ngay\s*)?(\d{1,2}\s*/\s*\d{1,2})\s*(?:trong|co san|nhan nha|don vao)", low)
    if m:
        return "свободно с " + m.group(1).replace(" ", "")
    if re.search(r"(?<![a-z])(trong san|con trong|dang trong|trong ngay|vao o ngay|don vao o ngay|o ngay|co san|"
                 r"con phong|con 1 phong|con can|available now|free now)(?![a-z])", low):
        return "свободно сейчас"
    return ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    cases = {"Cọc 1 đóng 1": ("залог 1 мес.", ""), "không cọc, trống sẵn vào ở ngay": ("без залога", "свободно сейчас"),
             "đặt cọc 3tr, ngày 5/12 trống": ("залог 3 млн", "свободно с 5/12"), "Cọc 2 tt 1. Trống từ 1/12": ("залог 2 мес.", "свободно с 1/12"),
             "Cho thuê phòng 2tr": ("", ""), "còn phòng, cọc 1 tháng": ("залог 1 мес.", "свободно сейчас")}
    bad = 0
    for t, exp in cases.items():
        got = (deposit(t), available(t))
        bad += got != exp
        print("OK " if got == exp else "ОШИБКА", t, got)
    print(f"ошибок: {bad} из {len(cases)}")
