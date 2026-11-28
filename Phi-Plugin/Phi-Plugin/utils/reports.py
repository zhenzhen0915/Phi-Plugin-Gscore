"""Pillow reports for archive updates and chart strengths."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from .branding import BRAND_LINE
from .glass import backdrop, panel, rounded_art
from .models import Record, Save
from .profile import BEST_CHARTS, MIN_CHARTS, MIN_RKS, ChartProfile, ProfileMetric

if TYPE_CHECKING:
    from .render import Renderer
    from .save_diff import ChartChange
    from .service import SaveUpdate

WIDTH = 1080
PROFILE_HEIGHT = 522
LINE = "#47617b"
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
        image = backdrop((WIDTH, height))
        panel(image, (38, 23, WIDTH - 38, 153))
        draw = ImageDraw.Draw(image)
        self.text(draw, 62, 36, title, 40)
        self.text(draw, 64, 101, self.renderer.fit(draw, subtitle, 705, 21), 21, MUTED)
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
            panel(image, (40, 224, 1040, 300), radius=13)
            self.text(draw, 60, 247, "成绩与榜单成员没有变化", 24, MUTED)
        for index, change in enumerate(changes):
            self.change_row(image, draw, change, 224 + index * 90)
        return self.renderer.encode(image)

    def change_row(self, image: Image.Image, draw: ImageDraw.ImageDraw, change: ChartChange, y: int) -> None:
        panel(image, (40, y, 1040, y + 80), radius=14)
        color = AMBER if change.status in ("退出榜单", "成绩移除") else CYAN
        draw.rounded_rectangle((47, y + 7, 154, y + 73), radius=5, fill="#263d4d")
        cover = self.renderer.cover(change.song_id)
        if cover is not None:
            rounded_art(image, cover, (48, y + 7, 154, y + 73), radius=7)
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
        image = backdrop((WIDTH, PROFILE_HEIGHT + 161))
        panel(image, (40, 26, WIDTH - 40, 102), radius=18)
        draw = ImageDraw.Draw(image)
        self.text(draw, 63, 44, self.renderer.fit(draw, save.nickname, 635, 30), 30)
        self.text(draw, WIDTH - 63, 47, f"存档 RKS  {save.summary.rks:.4f}", 25, CYAN, "ra")
        self.profile_section(image, result, 123)
        self.text(draw, WIDTH - 42, image.height - 24, BRAND_LINE, 15, MUTED, "ra")
        return self.renderer.encode(image)

    def profile_section(self, image: Image.Image, result: ChartProfile, top: int) -> None:
        left, right = 40, image.width - 40
        middle = image.width // 2
        panel(image, (left, top + 63, middle - 9, top + 458))
        panel(image, (middle + 9, top + 63, right, top + 458))
        draw = ImageDraw.Draw(image, "RGBA")
        self.text(draw, left, top + 5, "谱面实力分析", 31)
        self.text(
            draw,
            right,
            top + 17,
            f"有票谱面 {result.covered}/{result.eligible}   ·   选票 {result.votes:,}",
            19,
            MUTED,
            "ra",
        )
        self.radar(draw, result.dimensions, left, middle - 9, top)
        self.tag_group(draw, middle + 36, right - 28, top + 86, "强项词条", result.strong, CYAN)
        draw.line((middle + 36, top + 257, right - 28, top + 257), fill=LINE, width=1)
        self.tag_group(draw, middle + 36, right - 28, top + 274, "薄弱词条", result.weak, AMBER)
        self.text(
            draw,
            left,
            top + 474,
            f"单曲 RKS ≥ {MIN_RKS:g}，各取最高 {BEST_CHARTS} 张按投票加权。≈ 表示样本少于 {MIN_CHARTS} 张。",
            16,
            MUTED,
        )
        self.text(draw, left, top + 500, f"谱面标签 · 空游的小站 · {result.as_of:%Y-%m-%d}", 14, MUTED)

    def radar(
        self, draw: ImageDraw.ImageDraw, dimensions: list[ProfileMetric], left: int, right: int, top: int
    ) -> None:
        self.text(draw, left + 23, top + 84, "五维雷达", 20)
        values = [item.rks for item in dimensions if item.rks is not None]
        low = max(0, math.floor(min(values) - 1)) if values else 0
        high = max(low + 2, math.ceil(max(values) + 0.25)) if values else 20
        self.text(draw, right - 22, top + 88, f"RKS {low:g}–{high:g}", 15, MUTED, "ra")
        angles = [-math.pi / 2 + math.tau * i / len(dimensions) for i in range(len(dimensions))]
        cx, cy = (left + right) // 2, top + 265
        radius = 115

        def point(index: int, distance: float) -> tuple[float, float]:
            return cx + distance * math.cos(angles[index]), cy + distance * math.sin(angles[index])

        for index in range(len(angles)):
            x, y = point(index, radius)
            draw.line((cx, cy, x, y), fill=LINE, width=1)
        for ring in (0.25, 0.5, 0.75, 1.0):
            ring_points = [point(index, radius * ring) for index in range(len(angles))]
            draw.polygon(ring_points, outline=LINE if ring < 1 else "#6886a2", width=1)
        points = [
            point(i, radius * (item.rks - low) / (high - low)) if item.rks is not None else None
            for i, item in enumerate(dimensions)
        ]
        known = [p for p in points if p is not None]
        if len(known) == len(points):
            draw.polygon(known, fill=(81, 220, 238, 72))
        for start, end in zip(points, points[1:] + points[:1]):
            if start is not None and end is not None:
                draw.line((start, end), fill=(80, 229, 240, 60), width=8)
                draw.line((start, end), fill=CYAN, width=2)
        for x, y in known:
            draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(75, 245, 248, 70))
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill="#e3ffff", outline=CYAN, width=1)
        if not known:
            self.text(draw, cx, cy, "暂无可分析的带标签成绩", 18, MUTED, "mm")
        for index, item in enumerate(dimensions):
            x, y = point(index, 158)
            self.text(draw, round(x), round(y) - 12, item.name, 22, anchor="mt")
            score = "暂无样本" if item.rks is None else f"{item.rks:.2f}"
            if item.rks is not None and item.charts < MIN_CHARTS:
                score = f"≈{score} · {item.charts} 张"
            self.text(
                draw,
                round(x),
                round(y) + 17,
                score,
                18 if item.rks is not None else 15,
                CYAN if item.rks is not None else MUTED,
                "mt",
            )

    def tag_group(
        self, draw: ImageDraw.ImageDraw, x: int, right: int, y: int, title: str, tags: list[ProfileMetric], color: str
    ) -> None:
        draw.rounded_rectangle((x, y + 4, x + 4, y + 29), radius=2, fill=color)
        self.text(draw, x + 16, y, title, 25)
        if not tags:
            self.text(draw, x + 16, y + 53, "暂无可区分的词条", 20, MUTED)
        for index, item in enumerate(tags):
            row_y = y + 42 + index * 39
            self.text(draw, x + 16, row_y, self.renderer.fit(draw, item.name, right - x - 188, 22), 22)
            self.text(draw, right - 104, row_y + 4, f"{item.charts} 张", 16, MUTED, "ra")
            if item.rks is not None:
                self.text(draw, right, row_y, f"{item.rks:.2f}", 23, color, "ra")
