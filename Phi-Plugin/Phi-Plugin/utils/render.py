"""Pillow cards rendered in worker threads by the command layer."""

import math
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .branding import AVATAR_PATH, BRAND_LINE, CREDIT_LINE, PLATFORM_LABEL, PLUGIN_NAME, load_avatar
from .help_content import HELP_GROUPS, HelpItem
from .models import Best30, PhiError, RatedRecord, Save
from .profile import ChartProfile
from .reports import ReportPainter
from .save_diff import ChartChange
from .service import SaveUpdate

BACKGROUND = "#0b1422"
TEXT = "#eef5ff"
MUTED = "#9eafc6"


def find_font(custom: str = "") -> Path:
    candidates = [
        Path(custom) if custom else Path("__no_font__"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    font = next((p for p in candidates if p.is_file()), None)
    if font is None:
        raise PhiError("未找到字体，请在 Phi-Plugin 配置中设置 font_path，或使用 phi best 查询文字成绩。")
    return font


def grade(record: RatedRecord) -> str:
    if record.record.acc == 100:
        return "PHI"
    if record.record.fc:
        return "FC"
    score = record.record.score
    return next(
        (
            label
            for value, label in ((960000, "V"), (920000, "S"), (880000, "A"), (820000, "B"), (700000, "C"))
            if score >= value
        ),
        "F",
    )


class Renderer:
    def __init__(self, font_path: str = "", illustrations: Path | None = None, cover_cache: Path | None = None) -> None:
        self.font_path = find_font(font_path)
        self.illustrations = tuple(
            dict.fromkeys(path for path in (illustrations, AVATAR_PATH.parent, cover_cache) if path)
        )
        self._fonts: dict[int, ImageFont.FreeTypeFont] = {}

    def font(self, size: int) -> ImageFont.FreeTypeFont:
        if size not in self._fonts:
            self._fonts[size] = ImageFont.truetype(str(self.font_path), size)
        return self._fonts[size]

    def fit(self, draw: ImageDraw.ImageDraw, value: str, width: int, size: int) -> str:
        font = self.font(size)
        if draw.textlength(value, font=font) <= width:
            return value
        while value and draw.textlength(value + "…", font=font) > width:
            value = value[:-1]
        return value + "…"

    def cover_path(self, song_id: str) -> Path | None:
        for root in self.illustrations:
            for directory in (root / "illLow", root / "ill", root):
                for suffix in (".png", ".jpg", ".webp"):
                    path = directory / f"{song_id}{suffix}"
                    if path.is_file() and path.resolve().is_relative_to(root.resolve()):
                        return path
        return None

    def cover(self, song_id: str) -> Image.Image | None:
        path = self.cover_path(song_id)
        if path is None:
            return None
        with Image.open(path) as source:
            return source.convert("RGB")

    def best30(
        self,
        save: Save,
        result: Best30,
        title: str = "BEST 30",
        profile: ChartProfile | None = None,
        avatar: Image.Image | None = None,
    ) -> bytes:
        from .b30 import B30Painter

        return B30Painter(self).render(save, result, title, profile, avatar)

    def update_page(self, update: SaveUpdate, changes: list[ChartChange], total: int, page: int, pages: int) -> bytes:
        return ReportPainter(self).update_page(update, changes, total, page, pages)

    def profile(self, save: Save, result: ChartProfile) -> bytes:
        return ReportPainter(self).profile(save, result)

    def text_card(self, title: str, lines: list[str]) -> bytes:
        image = Image.new("RGB", (1050, 155 + 42 * len(lines)), BACKGROUND)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 1050, 7), fill="#78e2df")
        draw.text((32, 30), title, font=self.font(34), fill=TEXT)
        for i, line in enumerate(lines):
            draw.text((32, 100 + i * 42), self.fit(draw, line, 986, 23), font=self.font(23), fill=MUTED)
        draw.text((32, image.height - 28), f"{BRAND_LINE}  |  {CREDIT_LINE}", font=self.font(16), fill=MUTED)
        return self.encode(image)

    def help_item(self, draw: ImageDraw.ImageDraw, item: HelpItem, color: str, x: int, y: int) -> None:
        draw.rounded_rectangle((x, y, x + 292, y + 92), radius=28, fill="#0d141f")
        cx, cy = x + 40, y + 46
        draw.ellipse((cx - 27, cy - 27, cx + 27, cy + 27), fill="#25303e", outline=color, width=2)
        draw.regular_polygon((cx, cy, 23), 6, rotation=30, outline=color, width=1)
        draw.text((cx, cy), item.badge, font=self.font(15 if len(item.badge) > 3 else 18), fill=color, anchor="mm")
        title_size = 22
        while draw.textlength(item.name, font=self.font(title_size)) > 206:
            title_size -= 1
        draw.text((x + 76, y + 12), item.name, font=self.font(title_size), fill=TEXT)
        for index, example in enumerate(item.examples):
            size = 17
            while draw.textlength(example, font=self.font(size)) > 206:
                size -= 1
            draw.text((x + 76, y + 45 + index * 23), example, font=self.font(size), fill="#c2c9d6")

    def help(self) -> bytes:
        width, hero, row_height = 1280, 330, 108
        height = hero + sum(66 + math.ceil(len(group.items) / 4) * row_height + 18 for group in HELP_GROUPS) + 126
        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)
        for y in range(height):
            t = y / height
            draw.line((0, y, width, y), fill=(int(24 - 8 * t), int(26 + 5 * t), int(39 - 4 * t)))
        avatar = load_avatar()
        image.paste(ImageOps.fit(avatar, (930, hero), centering=(0.5, 0.65)), (350, 0))
        shade = Image.new("RGBA", (width, hero))
        shade_draw = ImageDraw.Draw(shade)
        for x in range(width):
            alpha = int(250 - 145 * min(max((x - 280) / 680, 0), 1))
            shade_draw.line((x, 0, x, hero), fill=(13, 19, 29, alpha))
        image.paste(shade, (0, 0), shade)
        draw.rectangle((0, 0, width, 5), fill="#f49eb7")
        draw.text((42, 45), "PHIGROS · COMMAND MENU", font=self.font(20), fill="#f5c6d6")
        mask = Image.new("L", (100, 100))
        ImageDraw.Draw(mask).ellipse((0, 0, 99, 99), fill=255)
        image.paste(ImageOps.fit(avatar, mask.size), (42, 132), mask)
        draw.ellipse((40, 130, 143, 233), outline="#f8d7e0", width=3)
        draw.text((166, 129), f"{PLUGIN_NAME} 帮助", font=self.font(46), fill=TEXT)
        draw.rounded_rectangle((168, 201, 334, 236), radius=10, fill="#d95f83")
        draw.text((251, 218), PLATFORM_LABEL, font=self.font(22), fill="white", anchor="mm")
        draw.text((352, 205), "v0.1.0", font=self.font(20), fill="#e5cbd6")
        draw.text((168, 253), "查分 · 推分 · 曲库 · 猜曲", font=self.font(23), fill="#e4d8e4")
        draw.text((42, 295), "推荐：私聊 phi登录 → 游戏内同步 → phi更新存档 → phi b30", font=self.font(18), fill=MUTED)
        y = hero
        for group in HELP_GROUPS:
            draw.rectangle((0, y, width, y + 56), fill="#2b2c3c")
            draw.rectangle((40, y + 19, 54, y + 37), fill="#f16b8b")
            draw.text((70, y + 10), group.name, font=self.font(28), fill=TEXT)
            offset = 86 + draw.textlength(group.name, font=self.font(28))
            draw.text((offset, y + 17), group.description, font=self.font(18), fill="#c0c1cf")
            y += 66
            for index, item in enumerate(group.items):
                self.help_item(draw, item, group.color, 32 + index % 4 * 308, y + index // 4 * row_height)
            y += math.ceil(len(group.items) / 4) * row_height + 18
        draw.line((40, y + 13, width - 40, y + 13), fill="#394254", width=1)
        draw.text((width // 2, y + 43), f"{BRAND_LINE}  ·  {CREDIT_LINE}", font=self.font(20), fill=MUTED, anchor="mm")
        draw.text(
            (width // 2, y + 78),
            "<参数> 为必填，[参数] 为可选 · SessionToken 为 25 位 · 支持曲名或别名",
            font=self.font(18),
            fill="#8e9aae",
            anchor="mm",
        )
        return self.encode(image)

    @staticmethod
    def encode(image: Image.Image) -> bytes:
        with BytesIO() as buffer:
            image.save(buffer, format="PNG")
            return buffer.getvalue()
