# База объявлений (SQLite): сохраняет, отбрасывает дубли, помнит, когда объявление впервые увидели.
import sqlite3
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def db_path():
    """У каждого города своя база: data/listings_<город>.db."""
    from core import cities, profile
    return DATA / f"listings_{cities.CURRENT['key']}{profile.db_suffix()}.db"  # свой файл у профиля (core/profile.py)

COLS = ["id", "source", "url", "title", "price", "district", "area_m2", "image", "text", "posted_at", "lat", "lng", "images"]  # images — JSON-список фото поста (коллаж ru1, 03.12)


def connect():
    DATA.mkdir(exist_ok=True)
    con = sqlite3.connect(db_path())
    con.execute(
        """CREATE TABLE IF NOT EXISTS ads (
            id TEXT PRIMARY KEY, source TEXT, url TEXT, title TEXT, price INTEGER,
            district TEXT, area_m2 REAL, image TEXT, text TEXT,
            posted_at REAL, first_seen REAL, last_seen REAL)"""
    )
    have = {r[1] for r in con.execute("PRAGMA table_info(ads)")}
    for col in ("lat", "lng"):  # добавлены позже — дописать в старую базу
        if col not in have:
            con.execute(f"ALTER TABLE ads ADD COLUMN {col} REAL")
    if "images" not in have:
        con.execute("ALTER TABLE ads ADD COLUMN images TEXT")
    return con


def save(con, ads, new_out=None):
    """Сохраняет объявления. Возвращает число новых; new_out (список) — сюда сами новые (для Telegram)."""
    now = time.time()
    new = 0
    for a in ads:
        row = [a.get(c) for c in COLS]
        cur = con.execute(
            "UPDATE ads SET last_seen=?, price=COALESCE(?, price), lat=COALESCE(?, lat), lng=COALESCE(?, lng), "
            "text=CASE WHEN length(?) > length(COALESCE(text, '')) THEN ? ELSE text END, "
            "images=COALESCE(images, ?), image=COALESCE(image, ?) WHERE id=?",
            (now, a.get("price"), a.get("lat"), a.get("lng"), a.get("text") or "", a.get("text"), a.get("images"), a.get("image"), a["id"]))
        if cur.rowcount == 0:
            con.execute(
                f"INSERT INTO ads ({','.join(COLS)}, first_seen, last_seen) VALUES ({','.join('?' * len(COLS))}, ?, ?)",
                row + [now, now],
            )
            new += 1
            if new_out is not None:
                new_out.append(a)
    con.commit()
    return new


def drop(con, ids):
    """Удалить объявления, которые при повторной проверке оказались не нужны (дороже бюджета, мусор)."""
    con.executemany("DELETE FROM ads WHERE id=?", [(i,) for i in ids])
    con.commit()


def recent(con, days):
    since = time.time() - days * 86400
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT * FROM ads WHERE COALESCE(posted_at, first_seen) >= ? ORDER BY COALESCE(posted_at, first_seen) DESC",
        (since,),
    ).fetchall()
    return [dict(r) for r in rows]
