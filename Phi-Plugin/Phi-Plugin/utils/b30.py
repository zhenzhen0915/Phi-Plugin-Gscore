"""Illustrated B30 poster and its 30-slot RKS distribution."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .branding import BRAND_LINE, CREDIT_LINE, load_avatar
from .models import Best30, RatedRecord, Save
from .rating import rks_distribution

if TYPE_CHECKING:
    from .render import Renderer

INK = "#f4f8ff"
DIM = "#b8c6d7"
CYAN = "#4bd6f3"
TINTS = {"EZ": (32, 104, 74), "HD": (36, 91, 142), "IN": (22, 113, 140), "AT": (154, 53, 79), "LEGACY": (84, 83, 106)}


class B30Painter:
    def __init__(self, renderer: Renderer) -> None:
        self.renderer = renderer

    def text(
        self,
        draw: ImageDraw.ImageDraw,
        xy: tuple[float, float],
        value: str,
        size: int,
        color: str = INK,
        anchor: str | None = None,
    ) -> None:
        draw.text(xy, value, font=self.renderer.font(size), fill=color, anchor=anchor)

    def divider(self, draw: ImageDraw.ImageDraw, y: int, title: str) -> None:
        self.text(draw, (600, y), title, 26, anchor="mm")
        for x in (32, 815):
            for offset, length in ((0, 190), (198, 94), (300, 48), (356, 14)):
                start = x + offset
                draw.polygon(
                    ((start + 5, y - 5), (start + length, y - 5), (start + length - 5, y + 5), (start, y + 5)), fill=INK
                )

    def card(self, image: Image.Image, item: RatedRecord | None, label: str, x: int, y: int) -> None:
        from .render import grade

        width, height = 366, 108
        tile = Image.new("RGB", (width, height), "#192738")
        mask = Image.new("L", tile.size)
        ImageDraw.Draw(mask).polygon(((30, 0), (365, 0), (365, 107), (0, 107)), fill=255)
        draw = ImageDraw.Draw(tile)
        if item is None:
            self.text(draw, (193, 50), "暂无 PHI 成绩" if label.startswith("P") else "暂无成绩", 22, DIM, "mm")
            image.paste(tile, (x, y), mask)
        else:
            tint = TINTS[item.chart.level]
            for column in range(width):
                amount = 0.38 + 0.45 * column / width
                draw.line((column, 0, column, height), fill=tuple(int(channel * amount) for channel in tint))
            cover = self.renderer.cover(item.song.id)
            if cover is not None:
                cover_mask = Image.new("L", (198, height))
                ImageDraw.Draw(cover_mask).polygon(((30, 0), (198, 0), (166, 107), (0, 107)), fill=255)
                tile.paste(ImageOps.fit(cover, cover_mask.size), (0, 0), cover_mask)
            else:
                draw.polygon(((30, 0), (198, 0), (166, 107), (0, 107)), fill="#263c52")
                self.text(draw, (91, 46), item.chart.level, 32, CYAN, "mm")
                self.text(draw, (91, 80), "暂无曲绘", 13, DIM, "mm")
            size = 20
            while size > 14 and draw.textlength(item.song.name, font=self.renderer.font(size)) > 170:
                size -= 1
            title = self.renderer.fit(draw, item.song.name, 170, size)
            self.text(draw, (276, 14), title, size, anchor="mm")
            record = item.record
            mark = grade(item)
            mark = "φ" if mark == "PHI" else mark
            color = "#eff776" if mark == "φ" else "#6bdef9" if mark in ("V", "FC") else INK
            self.text(draw, (209, 57), mark, 36 if len(mark) == 1 else 24, color, "mm")
            self.text(draw, (295, 56), str(record.score), 28, anchor="mm")
            draw.line((232, 77, 353, 77), fill="#c7dde6", width=1)
            self.text(draw, (278, 92), f"ACC {record.acc:.2f}%", 17, anchor="mm")
            draw.line((364, 1, 364, 106), fill="#ec5879" if item.chart.level == "AT" else CYAN, width=3)
            draw.polygon(
                ((8, 73), (75, 73), (66, 107), (0, 107)), fill="#ac284f" if item.chart.level == "AT" else "#086b91"
            )
            self.text(draw, (39, 81), f"{item.chart.level} {item.chart.constant:.1f}", 13, anchor="mm")
            self.text(draw, (35, 98), f"{item.rks:.2f}", 15, anchor="mm")
            image.paste(tile, (x, y), mask)
        draw = ImageDraw.Draw(image)
        draw.polygon(((x + 24, y - 9), (x + 57, y - 9), (x + 53, y + 6), (x + 20, y + 6)), fill=INK)
        self.text(draw, (x + 39, y - 2), label, 11, "#12202e", "mm")

    def header(self, image: Image.Image, save: Save, result: Best30, title: str) -> None:
        draw = ImageDraw.Draw(image)
        updated = datetime.fromisoformat(save.updated_at.replace("Z", "+00:00"))
        stamp = updated.astimezone(timezone(timedelta(hours=8))).strftime("%Y/%m/%d %H:%M:%S")
        self.text(draw, (730, 20), stamp + " UTC+8", 17, anchor="ra")
        draw.polygon(((85, 53), (745, 53), (713, 147), (53, 147)), fill="#101b2d")
        avatar = ImageOps.fit(load_avatar(), (157, 94))
        mask = Image.new("L", avatar.size)
        ImageDraw.Draw(mask).polygon(((32, 0), (156, 0), (124, 93), (0, 93)), fill=255)
        image.paste(avatar, (53, 53), mask)
        self.text(draw, (218, 68), f"课题 {save.summary.challenge}", 19, "#eeea89")
        draw.polygon(((199, 104), (333, 104), (326, 135), (192, 135)), fill=INK)
        self.text(draw, (262, 119), f"{result.rks:.4f}", 24, "#12202e", "mm")
        self.text(draw, (347, 75), self.renderer.fit(draw, save.nickname, 350, 29), 29)
        self.text(draw, (349, 115), f"{title}  ·  存档 RKS {save.summary.rks:.4f}", 17, DIM)
        data = " ".join(
            f"{count}{unit}" for count, unit in reversed(list(zip(save.money, ("KB", "MB", "GB", "TB", "PB")))) if count
        )
        self.text(draw, (60, 153), "DATA  " + (data or "暂无数据"), 15, DIM)
        draw.polygon(((831, 36), (1167, 36), (1137, 146), (801, 146)), fill="#101b2d")
        draw.line((831, 36, 801, 146), fill=INK, width=3)
        for column, level in enumerate(("EZ", "HD", "IN", "AT")):
            cx = 890 + column * 72
            self.text(draw, (cx, 55), level, 16, anchor="mm")
            for row, values in enumerate((save.summary.cleared, save.summary.full_combo, save.summary.phi)):
                value = values[column] if column < len(values) else 0
                self.text(draw, (cx, 82 + row * 25), str(value), 16, anchor="mm")
        for row, label in enumerate(("C", "FC", "PHI")):
            self.text(draw, (840, 82 + row * 25), label, 15, anchor="mm")

    def analysis(self, image: Image.Image, result: Best30, y: int) -> None:
        draw = ImageDraw.Draw(image)
        self.divider(draw, y, "B30 数据分析")
        top, bottom = y + 45, y + 419
        for left, right in ((32, 380), (399, 1170)):
            draw.polygon(((left + 22, top), (right, top), (right - 22, bottom), (left, bottom)), fill="#101b29")
            draw.line((left + 22, top, right, top), fill="#b6c6d7", width=2)
            draw.line((left, bottom, right - 22, bottom), fill=CYAN, width=2)
        self.text(draw, (66, top + 20), "PERFORMANCE SUMMARY", 13, CYAN)
        self.text(draw, (66, top + 42), "成绩构成", 25)
        self.text(draw, (66, top + 87), f"RKS  {result.rks:.4f}", 32, CYAN)
        slots = rks_distribution(result)
        phi_sum = sum(slot.value for slot in slots if slot.group == "phi")
        best_sum = sum(slot.value for slot in slots if slot.group == "best")
        lines = (
            f"Phi3 贡献     {phi_sum / 30:.4f}",
            f"Best27 贡献  {best_sum / 30:.4f}",
            f"有效成绩位   {sum(slot.filled for slot in slots)} / 30",
            f"Best27 平均 ACC  {sum(item.record.acc for item in result.best) / len(result.best):.2f}%"
            if result.best
            else "Best27 平均 ACC  暂无成绩",
        )
        for index, line in enumerate(lines):
            self.text(draw, (66, top + 148 + 34 * index), line, 18, DIM)
        self.text(draw, (66, bottom - 48), "Phi3 + Best27，总和 ÷ 30", 16, DIM)
        self.text(draw, (66, bottom - 25), "空位计 0，Overflow 不参与计算", 14, DIM)
        self.text(draw, (439, top + 20), "RKS DISTRIBUTION", 13, CYAN)
        self.text(draw, (439, top + 42), "等效 RKS 直方图", 26)
        self.text(draw, (1124, top + 25), "平均 RKS", 14, DIM, "ra")
        self.text(draw, (1124, top + 43), f"{result.rks:.4f}", 27, anchor="ra")
        values = [slot.value for slot in slots]
        low = max(0, math.floor((min(values) - 0.25) * 2) / 2)
        high = max(low + 1, math.ceil((max(values) + 0.15) * 2) / 2)
        gx, gy, gw, gh = 480, top + 108, 643, 202

        def coordinate(value: float) -> float:
            return gy + gh - (value - low) / (high - low) * gh

        for index in range(5):
            value = low + index * (high - low) / 4
            yy = coordinate(value)
            draw.line((gx, yy, gx + gw, yy), fill="#334254", width=1)
            self.text(draw, (gx - 10, yy), f"{value:.2f}", 12, DIM, "rm")
        for index, slot in enumerate(slots):
            left = gx + index * gw / 30 + 2
            right = gx + (index + 1) * gw / 30 - 3
            color = INK if slot.group == "phi" else "#28bcdc"
            if slot.filled:
                draw.rectangle((left, coordinate(slot.value), right, gy + gh), fill=color)
            else:
                draw.rectangle((left, gy + gh - 3, right, gy + gh), fill="#69778a")
            self.text(draw, ((left + right) / 2, gy + gh + 12), slot.label, 9, DIM, "mm")
        average_y = coordinate(sum(values) / 30)
        draw.line((gx, average_y, gx + gw, average_y), fill="#fff59e", width=2)
        self.text(draw, (gx + gw - 3, average_y - 5), f"AVG {result.rks:.4f}", 12, "#fff59e", "rs")
        for left, label, color in ((590, "P1–P3", INK), (756, "B1–B27", "#28bcdc"), (942, "空位", "#69778a")):
            draw.rectangle((left, bottom - 27, left + 10, bottom - 17), fill=color)
            self.text(draw, (left + 17, bottom - 29), label, 13, DIM)

    def render(self, save: Save, result: Best30, title: str) -> bytes:
        best_rows = max(1, math.ceil(len(result.best) / 3))
        after_best = 338 + best_rows * 132
        overflow_rows = math.ceil(len(result.overflow) / 3)
        analysis_y = after_best + (70 + overflow_rows * 132 if overflow_rows else 0) + 38
        height = analysis_y + 550 + (30 if result.unknown else 0)
        background = self.renderer.cover(result.best[0].song.id) if result.best else None
        if background is None:
            background = load_avatar()
        image = ImageOps.fit(background, (1200, height)).filter(ImageFilter.GaussianBlur(35))
        image = Image.blend(Image.new("RGB", image.size, "#101e35"), image, 0.24)
        draw = ImageDraw.Draw(image)
        for x in range(-height, 1200, 250):
            draw.line((x, 0, x + height // 3, height), fill="#344157", width=1)
        self.header(image, save, result, title)
        for index in range(3):
            self.card(
                image, result.phi[index] if index < len(result.phi) else None, f"P{index + 1}", 25 + index * 392, 192
            )
        self.divider(draw, 321, "BEST 27")
        for index, item in enumerate(result.best):
            self.card(image, item, f"#{index + 1}", 25 + index % 3 * 392, 338 + index // 3 * 132)
        if result.overflow:
            self.divider(draw, after_best + 17, "OVER FLOW")
            for index, item in enumerate(result.overflow):
                self.card(image, item, f"#{index + 28}", 25 + index % 3 * 392, after_best + 70 + index // 3 * 132)
        self.analysis(image, result, analysis_y)
        footer = analysis_y + 456
        self.text(draw, (600, footer), BRAND_LINE, 28, anchor="mm")
        self.text(draw, (600, footer + 37), CREDIT_LINE, 17, DIM, "mm")
        missing = {
            item.song.id
            for item in result.phi + result.best + result.overflow
            if self.renderer.cover_path(item.song.id) is None
        }
        if missing:
            self.text(draw, (600, footer + 65), f"{len(missing)} 首歌曲暂缺曲绘", 14, DIM, "mm")
        if result.unknown:
            self.text(
                draw,
                (600, height - 18),
                f"{len(result.unknown)} 个谱面缺少定数，计算结果不完整 · 请更新曲库",
                16,
                "#fff59e",
                "mm",
            )
        return self.renderer.encode(image)
