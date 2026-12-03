# Общий запуск браузера для Facebook и TikTok: у каждого свой профиль (fb_profile/, tt_profile/), вход сохраняется.
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def open_browser(pw, profile="fb_profile", headless=False):
    path = ROOT / profile
    path.mkdir(exist_ok=True)
    opts = dict(user_data_dir=str(path), headless=headless, locale="vi-VN",
                viewport={"width": 1280, "height": 900}, args=["--disable-blink-features=AutomationControlled"])
    for channel in ("chrome", "msedge"):
        try:
            return pw.chromium.launch_persistent_context(channel=channel, **opts)
        except Exception:
            continue
    return pw.chromium.launch_persistent_context(**opts)

