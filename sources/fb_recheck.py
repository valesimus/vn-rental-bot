# Дочитать старые FB-объявления без цены, уже лежащие в базах (от пользователя 27.11: «в непонятном много, где цена прописана»).
# Зовёт facebook.fetch в конце прохода: по limit постов за раз, результат сразу в базы всех страниц (цена вне бюджета — удаление).
import re
import sqlite3
import time
from pathlib import Path

from core import profile
from core.price import short_price, text_price

ROOT = Path(__file__).resolve().parent.parent
_TRIED = {}  # url -> время попытки (в этом запуске бота не повторять чаще раза в 6 ч)


def _dbs():
    return {n: ROOT / "data" / f"listings_nhatrang{'_' + n if n else ''}.db" for n in ["", "nt2pn", "big", "short"]}


def run(ctx, cfg, limit=40):
    import json
    base = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))  # бюджеты страниц — из исходного config
    from sources.facebook import _full_many
    todo = {}
    for n, db in _dbs().items():
        if not db.exists():
            continue
        con = sqlite3.connect(db, timeout=30)
        for i, u in con.execute("SELECT id, url FROM ads WHERE source='Facebook' AND price IS NULL AND id LIKE 'fb:%' "
                                "ORDER BY first_seen DESC"):
            if time.time() - _TRIED.get(u, 0) > 6 * 3600:
                todo.setdefault(u, []).append((n, i))
        con.close()
    urls = list(todo)[:limit]
    if not urls:
        return
    for u in urls:
        _TRIED[u] = time.time()
    full = _full_many(ctx, urls, cfg.get("parallel_tabs", 4))
    fixed = dropped = 0
    for u in urls:
        t = full.get(u) or ""
        for n, i in todo[u]:
            con = sqlite3.connect(_dbs()[n], timeout=30)
            row = con.execute("SELECT title, text FROM ads WHERE id=?", (i,)).fetchone()
            if not row:
                con.close()
                continue
            title, old = row
            body = old.split("] ", 1)[-1]
            if len(t) <= len(body) or re.sub(r"\W+", "", body)[:25] not in re.sub(r"\W+", "", t):
                con.close()
                continue
            new = ((old.split("] ", 1)[0] + "] ") if old.startswith("[") else "") + t
            new = new[:1500]
            p = (short_price if n == "short" else text_price)(title, new)
            pc = profile.apply(base, n)
            if p is not None and not (pc["min_price"] <= p <= pc["max_price"]):
                con.execute("DELETE FROM ads WHERE id=?", (i,))
                dropped += 1
            else:
                con.execute("UPDATE ads SET text=?, price=? WHERE id=?", (new, p, i))
                fixed += p is not None
            con.commit()
            con.close()
    profile.apply(base, "")
    print(f"  [facebook] дочитано старых без цены: {len(urls)}, цена найдена {fixed}, удалено вне бюджета {dropped}")
