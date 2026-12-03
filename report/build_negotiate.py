# Страница negotiate.html «Отели: цена за месяц»: дешёвые отдельные комнаты/студии с Booking (sources/booking.py).
# Расчёт (от пользователя 23.11): цена за ночь ×30 → минус комиссия Booking (~15%) = потолок; плюс хозяину выгодна
# полная загрузка на месяц и меньше уборок → цель ≈ 75% от ×30 (6–7 $/ночь → ~150 $/мес). Настройки — config "negotiate".
import html
import time
import urllib.parse
from pathlib import Path

from core import cities

OUT = Path(__file__).resolve().parent.parent / "negotiate.html"


def _ask(target_vnd):
    return (f"Chào anh/chị, em muốn thuê 1 phòng theo tháng (ở lâu dài, từ 1 tháng trở lên). "
            f"Giá tháng khoảng {target_vnd / 1e6:.1f} triệu được không ạ? Điện nước tính thế nào ạ?")


def build(rows, cfg=None):
    n = (cfg or {}).get("negotiate", {})
    rate, comm, k = n.get("usd_vnd", 26000), n.get("commission", 0.15), n.get("target", 0.75)
    max_night = n.get("max_night_usd", 12) * rate
    city = cities.CURRENT["name"]
    usd = lambda v: f"{v / rate:.0f} $"
    trs = []
    for r in rows:
        night = r.get("night") or r["total"] // 30
        if night > max_night:
            continue
        month, ceil, target = night * 30, night * 30 * (1 - comm), night * 30 * k
        maps = "https://www.google.com/maps/search/" + urllib.parse.quote(f"{r['name']} {cities.CURRENT.get('booking', 'Nha Trang')}")
        km = f"{r['km']:.1f}" if r["km"] is not None else "?"
        trs.append(
            f"<tr><td><a href='{html.escape(r['url'])}' target=_blank>{html.escape(r['name'])}</a>"
            f"<div class=s>{html.escape(r['room'])}</div></td><td>{km}</td>"
            f"<td>{round(night / 1000)}k<div class=s>{night / rate:.1f} $</div></td>"
            f"<td>{month / 1e6:.1f} млн<div class=s>{usd(month)}</div></td>"
            f"<td>{ceil / 1e6:.1f} млн<div class=s>{usd(ceil)}</div></td>"
            f"<td><b>{target / 1e6:.1f} млн</b><div class=s><b>{usd(target)}</b></div></td>"
            f"<td>{r['score'] or ''}</td><td><a href='{maps}' target=_blank>карта / телефон</a></td></tr>")
    page = f"""<!doctype html><html lang=ru><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Отели: цена за месяц</title>
<style>
:root{{--bg:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e5e5ea;--acc:#0a66c2}}
@media (prefers-color-scheme:dark){{:root{{--bg:#111;--fg:#eee;--mut:#9a9a9f;--line:#2c2c2e;--acc:#4ea1ff}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1060px;padding:16px}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid var(--line);padding:7px 6px;text-align:left;vertical-align:top}}
th{{color:var(--mut);font-weight:500;font-size:13px}}a{{color:var(--acc)}}.s{{color:var(--mut);font-size:13px}}
.box{{border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:12px 0}}
.wrap{{overflow-x:auto}}
</style></head><body>
<p><a href="listings.html">← к объявлениям</a></p>
<h1>Отели: цена за месяц — {html.escape(city)}</h1>
<p class=s>Booking.com, отдельные комнаты и студии (без коек) до {n.get('max_night_usd', 12)} $ за ночь; обновлено {time.strftime('%d.%m %H:%M')}.
Курс ≈ {rate:,} ₫ за 1 $.</p>
<div class=box><b>Как считается цена на месяц</b><br>
• <b>×30</b> — цена за ночь × 30 ночей (столько отель получил бы через Booking при полной загрузке).<br>
• <b>Потолок</b> = ×30 минус комиссия Booking {comm:.0%} — столько отель реально получает на руки; дороже не соглашаться.<br>
• <b>Цель</b> = {k:.0%} от ×30 — за гарантированную загрузку на весь месяц (нет пустых ночей) и меньше работы персоналу
(уборка раз в неделю, без ежедневной смены белья). Пример: 6,5 $ за ночь → ×30 = 195 $ → потолок 166 $ → цель ≈ 146 $.<br>
<span class=s>Свет обычно отдельно (по счётчику ~3,5–4,5k за кВт·ч) — уточнить. Текст для Zalo/звонка (с целью конкретного отеля):</span><br>
<i>{html.escape(_ask(150 * rate))}</i></div>
<div class=wrap><table><tr><th>Место</th><th>км до центра</th><th>за ночь</th><th>×30</th><th>потолок</th><th>цель / мес</th><th>оценка</th><th></th></tr>
{''.join(trs)}</table></div></body></html>"""
    OUT.write_text(page, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    import json
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    from sources import booking
    cfg = json.loads((OUT.parent / "config.json").read_text(encoding="utf-8"))
    cities.use(cfg["city"])
    print(build(booking.fetch(cfg), cfg))
