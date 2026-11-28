"""Shared plugin identity and upstream attribution."""

from pathlib import Path

from PIL import Image, ImageDraw

PLUGIN_NAME = "Phi-Plugin"
PLATFORM_LABEL = "On Gscore"
ORIGINAL_AUTHOR = "Catrong"
UPSTREAM_URL = "https://github.com/Catrong/phi-plugin"
CREDIT_LINE = f"原作者：{ORIGINAL_AUTHOR} 及 phi-plugin 贡献者"
BRAND_LINE = f"{PLUGIN_NAME} · {PLATFORM_LABEL}"
AVATAR_PATH = Path(__file__).resolve().parents[1] / "resources" / "avatar.jpg"


def load_avatar() -> Image.Image:
    if AVATAR_PATH.is_file():
        with Image.open(AVATAR_PATH) as source:
            return source.convert("RGB")

    avatar = Image.new("RGB", (320, 320), "#162637")
    draw = ImageDraw.Draw(avatar)
    draw.polygon(((0, 240), (320, 124), (320, 320), (0, 320)), fill="#24475b")
    draw.polygon(((0, 259), (320, 143), (320, 153), (0, 269)), fill="#385e71")
    draw.ellipse((94, 105, 226, 214), outline="#b3f3f3", width=13)
    draw.line((176, 74, 144, 246), fill="#b3f3f3", width=14)
    return avatar
