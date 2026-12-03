# Вход в Facebook ПЕРЕД поиском (нужен группам и Marketplace): проверяет сохранённый вход по cookie c_user;
# если входа нет — открывает страницу входа и ждёт, пока человек войдёт сам. При пустом fb_groups.txt ищет группы города.
import time

from sources.browser import open_browser

WAIT_MIN = 10
FB = "https://www.facebook.com"


def has_cookie(ctx, origin, name):
    try:
        return any(c["name"] == name and c["value"] for c in ctx.cookies(origin))
    except Exception:
        return False


def ensure_login(cfg):
    """True — вход в Facebook есть (или выполнен)."""
    from playwright.sync_api import sync_playwright

    if not any(cfg["sources"].get(k) for k in ("facebook", "marketplace")):
        return False
    print("Проверяю вход в Facebook...")
    with sync_playwright() as pw:
        try:
            ctx = open_browser(pw, "fb_profile")
        except Exception as e:
            print(f"  браузер не открылся ({e})")
            return False
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if has_cookie(ctx, FB, "c_user"):
                print("  Facebook: вход есть")
            else:
                page.goto(FB + "/login", wait_until="domcontentloaded")
                page.bring_to_front()
                print(f"  Facebook: войдите в открывшемся окне (лучше запасным аккаунтом). Жду до {WAIT_MIN} мин...")
                end = time.time() + WAIT_MIN * 60
                while time.time() < end and not has_cookie(ctx, FB, "c_user"):
                    time.sleep(3)
                if not has_cookie(ctx, FB, "c_user"):
                    print("  Facebook: вход не дождался — этот запуск без Facebook")
                    return False
                print("  Facebook: вход выполнен")
                time.sleep(3)
            # первый запуск в городе: найти группы аренды
            if cfg["sources"].get("facebook"):
                from sources import facebook
                mark = facebook.ROOT / "data" / f"fb_discover_{facebook.cities.CURRENT['key']}.txt"
                if not facebook.load_groups() or not mark.exists() or time.time() - mark.stat().st_mtime > 7 * 86400:
                    print("  Facebook: ищу группы аренды города (1–2 мин)...")
                    try:
                        n = facebook.discover_groups(page)
                        print(f"  Facebook: записано групп: {n} ({facebook.groups_file().name})")
                        mark.write_text(time.strftime("%Y-%m-%d %H:%M"))  # раз в неделю — новые группы (в т.ч. русские); только после удачи
                    except Exception as e:
                        print(f"  Facebook: поиск групп прерван ({e})")
            return True
        except Exception as e:  # окно закрыли руками и т.п.
            print(f"  Facebook: вход прерван ({e})")
            return False
        finally:
            try:
                ctx.close()
            except Exception:
                pass
