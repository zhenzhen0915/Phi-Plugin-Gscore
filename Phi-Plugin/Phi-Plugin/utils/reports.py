"""Pillow reports for archive updates and chart strengths."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageOps

from .branding import BRAND_LINE
from .models import Record, Save
from .profile import BEST_CHARTS, MIN_CHARTS, MIN_RKS, ChartProfile, ProfileMetric

if TYPE_CHECKING:
    from .render import Renderer
    from .save_diff import ChartChange
    from .service import SaveUpdate

WIDTH = 1080
BACKGROUND = "#101a26"
PANEL = "#182738"
LINE = "#304557"
TEXT = "#f2f8fb"
MUTED = "#b0c4d1"
CYAN = "#79ebee"
AMBER = "#ffbe91"


class ReportPainter:
    def __init__(self, renderer: Renderer) -> None:
        self.renderer = renderer

    def text(
        self, draw: ImageDraw.ImageDraw, x: int, y: int, label: str, size: int, color: str = TEXT, anchor: str = "la"
    ) -> None:
        draw.text((x, y), label, fill=color, font=self.renderer.font(size), anchor=anchor)

    def canvas(self, height: int, title: str, subtitle: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
        image = Image.new("RGB", (WIDTH, height), BACKGROUND)
        draw = ImageDraw.Draw(image)
        draw.polygon(((0, 0), (WIDTH, 0), (WIDTH, 146), (0, 180)), fill="#192f40")
        draw.polygon(((777, 0), (1080, 0), (1080, 8), (759, 8)), fill=CYAN)
        self.text(draw, 42, 32, title, 42)
        self.text(draw, 44, 96, self.renderer.fit(draw, subtitle, 740, 21), 21, MUTED)
        self.text(draw, WIDTH - 42, height - 40, BRAND_LINE, 15, MUTED, "ra")
        return image, draw

    def update_page(self, update: SaveUpdate, changes: list[ChartChange], total: int, page: int, pages: int) -> bytes:
        before, after = update.before, update.after
        stamp = datetime.fromisoformat(after.updated_at.replace("Z", "+00:00"))
        stamp = stamp.astimezone(timezone(timedelta(hours=8)))
        image, draw = self.canvas(
            270 + 90 * max(1, len(changes)), "云存档已更新", f"{after.nickname}  ·  {stamp:%Y/%m/%d %H:%M:%S} UTC+8"
        )
        delta = after.summary.rks - before.summary.rks
        self.text(draw, WIDTH - 42, 45, f"RKS  {after.summary.rks:.4f}", 31, CYAN, "ra")
        self.text(draw, WIDTH - 42, 97, f"{delta:+.4f}", 24, AMBER if delta < 0 else MUTED, "ra")
        self.text(draw, 44, 180, f"谱面变动  {total}", 25)
        if pages > 1:
            self.text(draw, WIDTH - 44, 184, f"{page} / {pages}", 20, MUTED, "ra")
        if changes:
            self.text(draw, 501, 191, "更新前", 17, MUTED)
            self.text(draw, 711, 191, "更新后", 17, MUTED)
            self.text(draw, 932, 191, "榜位", 17, MUTED)
            self.text(draw, 44, image.height - 40, "B 代表 Best27   ·   P 代表 Phi3", 15, MUTED)
        else:
            draw.rounded_rectangle((40, 224, 1040, 300), radius=13, fill=PANEL)
            self.text(draw, 60, 247, "成绩与榜单成员没有变化", 24, MUTED)
        for index, change in enumerate(changes):
            self.change_row(image, draw, change, 224 + index * 90)
        return self.renderer.encode(image)

    def change_row(self, image: Image.Image, draw: ImageDraw.ImageDraw, change: ChartChange, y: int) -> None:
        draw.rounded_rectangle((40, y, 1040, y + 80), radius=11, fill=PANEL)
        color = AMBER if change.status in ("退出榜单", "成绩移除") else CYAN
        draw.rounded_rectangle((47, y + 7, 154, y + 73), radius=5, fill="#263d4d")
        cover = self.renderer.cover(change.song_id)
        if cover is not None:
            image.paste(ImageOps.fit(cover, (106, 66)), (48, y + 7))
        else:
            self.text(draw, 101, y + 40, change.level, 22, MUTED, "mm")
        self.text(draw, 171, y + 10, self.renderer.fit(draw, change.name, 309, 23), 23)
        difficulty = change.level if change.constant is None else f"{change.level} {change.constant:.1f}"
        self.text(draw, 171, y + 44, f"{difficulty}   ·   {change.status}", 17, color)
        self.record(draw, change.before, change.rks(change.before), 501, y)
        self.text(draw, 684, y + 26, "→", 22, color, "ma")
        self.record(draw, change.after, change.rks(change.after), 711, y)
        self.text(draw, 1022, y + 10, change.old_positions.labels(), 16, MUTED, "ra")
        self.text(draw, 1022, y + 43, change.new_positions.labels(), 17, color, "ra")

    def record(self, draw: ImageDraw.ImageDraw, record: Record | None, rks: float | None, x: int, y: int) -> None:
        if record is None:
            self.text(draw, x, y + 25, "—", 22, MUTED)
            return
        mark = "   PHI" if record.acc == 100 else "   FC" if record.fc else ""
        self.text(draw, x, y + 10, f"{record.score:,}{mark}", 22)
        details = f"{record.acc:.4f}%"
        if rks is not None:
            details += f"  ·  {rks:.2f} RKS"
        self.text(draw, x, y + 45, details, 15, MUTED)

    def profile(self, save: Save, result: ChartProfile) -> bytes:
        image, draw = self.canvas(716, "谱面实力分析", save.nickname)
        self.text(draw, WIDTH - 42, 44, f"存档 RKS  {save.summary.rks:.4f}", 31, CYAN, "ra")
        self.text(
            draw,
            44,
            144,
            f"单曲 RKS ≥ {MIN_RKS:g}   ·   有票谱面 {result.covered}/{result.eligible}   ·   选票 {result.votes:,}",
            20,
            MUTED,
        )
        draw.rounded_rectangle((40, 194, 558, 621), radius=16, fill=PANEL)
        draw.rounded_rectangle((578, 194, 1040, 621), radius=16, fill=PANEL)
        self.radar(draw, result.dimensions)
        self.tag_group(draw, 226, "强项词条", result.strong, CYAN)
        draw.line((607, 410, 1009, 410), fill=LINE, width=1)
        self.tag_group(draw, 430, "薄弱词条", result.weak, AMBER)
        self.text(
            draw,
            44,
            638,
            f"同标签取最高 {BEST_CHARTS} 首单曲 RKS，按投票占比加权，至少 {MIN_CHARTS} 首才评分。",
            17,
            MUTED,
        )
        self.text(draw, 44, 676, f"标签选票 · 空游的小站（kyou.net.cn） · {result.as_of:%Y-%m-%d}", 15, MUTED)
        return self.renderer.encode(image)

    def radar(self, draw: ImageDraw.ImageDraw, dimensions: list[ProfileMetric]) -> None:
        self.text(draw, 62, 215, "五维雷达", 22)
        values = [item.rks for item in dimensions if item.rks is not None]
        low = max(0, math.floor(min(values) - 0.5)) if values else 0
        high = max(low + 2, math.ceil(max(values) + 0.5)) if values else 20
        angles = [-math.pi / 2 + math.tau * i / len(dimensions) for i in range(len(dimensions))]

        def point(index: int, radius: float) -> tuple[float, float]:
            return 299 + radius * math.cos(angles[index]), 415 + radius * math.sin(angles[index])

        axes = [point(index, 124) for index in range(len(angles))]
        for x, y in axes:
            draw.line((299, 415, x, y), fill=LINE, width=1)
        for radius in (31, 62, 93, 124):
            draw.polygon([point(index, radius) for index in range(len(angles))], outline=LINE, width=1)
        points = [
            point(i, 124 * (item.rks - low) / (high - low)) if item.rks is not None else None
            for i, item in enumerate(dimensions)
        ]
        known = [p for p in points if p is not None]
        if len(known) == len(points):
            draw.polygon(known, fill="#285866")
        for start, end in zip(points, points[1:] + points[:1]):
            if start is not None and end is not None:
                draw.line((start, end), fill=CYAN, width=3)
        for x, y in known:
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=CYAN)
        for index, item in enumerate(dimensions):
            x, y = point(index, 172)
            self.text(draw, round(x), round(y) - 15, item.name, 22, anchor="mt")
            self.text(
                draw,
                round(x),
                round(y) + 15,
                f"{item.rks:.2f}" if item.rks is not None else "样本不足",
                18 if item.rks is not None else 15,
                CYAN if item.rks is not None else MUTED,
                "mt",
            )
        self.text(draw, 62, 582, f"等效 RKS 刻度  {low:g}–{high:g}", 16, MUTED)

    def tag_group(self, draw: ImageDraw.ImageDraw, y: int, title: str, tags: list[ProfileMetric], color: str) -> None:
        draw.rectangle((607, y + 3, 611, y + 29), fill=color)
        self.text(draw, 625, y, title, 26)
        if not tags:
            self.text(draw, 625, y + 57, "暂无可区分的词条", 21, MUTED)
        for index, item in enumerate(tags):
            row_y = y + 49 + index * 42
            self.text(draw, 625, row_y, self.renderer.fit(draw, item.name, 235, 22), 22)
            self.text(draw, 904, row_y + 4, f"{item.charts} 谱面", 16, MUTED, "ra")
            if item.rks is not None:
                self.text(draw, 1009, row_y, f"{item.rks:.2f}", 23, color, "ra")
