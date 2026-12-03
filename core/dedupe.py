# Повторы одного объявления (от пользователя 03.12: «защита от повторяющихся постов»): одну квартиру постят в 5–10 групп,
# с чуть разным текстом, и в Marketplace. id по тексту (sources/facebook.py) ловит только точные копии.
# Повтор = та же цена и (тот же телефон, или тексты похожи ≥ 70%, или одно фото — dHash, report/build_ru1.py).
import re

from core.district import plain

_PHONE = re.compile(r"(?<!\d)(0\d{2,3})[\s.\-]?(\d{3})[\s.\-]?(\d{3,4})(?!\d)")


def _body(text):
    t = text or ""
    return t.split("] ", 1)[1] if t.startswith("[") and "] " in t else t


def phones(text):
    return {"".join(m.groups()) for m in _PHONE.finditer(text or "")}


def shingles(text, k=4):
    w = re.findall(r"[a-zа-я0-9]+", plain(_body(text)))[:120]
    return {" ".join(w[i:i + k]) for i in range(max(1, len(w) - k + 1))} if w else set()


def similar(a, b):
    if len(a) < 8 or len(b) < 8:
        return 0.0  # короткий текст («Cho thuê», заголовок MP) — по нему не склеивать
    return len(a & b) / min(len(a), len(b))


def hamming(x, y):
    return bin(x ^ y).count("1")


def group(rows, img_hash=None):
    """rows — объявления (dict с price/text/title; сначала свежие). -> [[главное, повтор, …], …] в том же порядке.
    img_hash(row) -> int|None — dHash фото (необязательно)."""
    feats = []
    for r in rows:
        t = f"{r.get('title') or ''}\n{r.get('text') or ''}"
        feats.append((r.get("price"), phones(t), shingles(t), img_hash(r) if img_hash else None))
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(rows)):
        pi, ph_i, sh_i, h_i = feats[i]
        for j in range(i):
            pj, ph_j, sh_j, h_j = feats[j]
            if pi != pj:
                continue  # разная цена — разные квартиры (или одна, но с новой ценой — пусть видно)
            if ((ph_i & ph_j) and similar(sh_i, sh_j) >= 0.35) or similar(sh_i, sh_j) >= 0.7 \
                    or (h_i is not None and h_j is not None and hamming(h_i, h_j) <= 6):
                parent[root(i)] = root(j)
    groups = {}
    for i in range(len(rows)):
        groups.setdefault(root(i), []).append(rows[i])
    return list(groups.values())


def unique(rows, img_hash=None):
    """Только первое (самое свежее) из каждой группы повторов; у него поле dups — сколько ещё копий."""
    out = []
    for g in group(rows, img_hash):
        head = dict(g[0])
        head["dups"] = len(g) - 1
        out.append(head)
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    rows = [
        {"price": 5_000_000, "title": "Studio Lộc Thọ", "text": "[Группа 1] Cho thuê studio Lộc Thọ full nội thất, ban công, giá 5tr/tháng, LH 0905 123 456"},
        {"price": 5_000_000, "title": "Studio Lộc Thọ", "text": "[Группа 2] Cho thuê studio Lộc Thọ full nội thất, có ban công, giá 5tr/tháng. LH 0905.123.456"},
        {"price": 5_000_000, "title": "Studio Tân Lập", "text": "[Группа 1] Studio Tân Lập mới xây, cửa sổ lớn, giá 5tr/tháng, LH 0912 000 111"},
        {"price": 6_000_000, "title": "Studio Lộc Thọ", "text": "[Группа 3] Cho thuê studio Lộc Thọ full nội thất, ban công, giá 6tr/tháng, LH 0905 123 456"},
    ]
    g = group(rows)
    print([len(x) for x in g], "ожидалось [2, 1, 1]")
