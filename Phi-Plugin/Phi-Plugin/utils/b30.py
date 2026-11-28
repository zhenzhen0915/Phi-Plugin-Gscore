"""Illustrated B30 poster and its 30-slot RKS distribution."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from PIL import Image, ImageOps

from .branding import BRAND_LINE, CREDIT_LINE, load_avatar
from .glass import ScoreCanvas
from .models import Best30, RatedRecord, Save
from .profile import ChartProfile
from .rating import rks_distribution
from .reports import PROFILE_HEIGHT, ReportPainter

if TYPE_CHECKING:
    from .render import Renderer

B30_OUTPUT_WIDTH = 1560
B30_PNG_TARGET = 3_000_000
INK = "#f4f8ff"
DIM = "#b8c6d7"
CYAN = "#4bd6f3"
TINTS = {"EZ": (32, 104, 74), "HD": (36, 91, 142), "IN": (22, 113, 140), "AT": (154, 53, 79), "LEGACY": (84, 83, 106)}


class B30Painter:
    def __init__(self, renderer: Renderer) -> None:
        self.renderer = renderer

    def text(
        self,
        draw: ScoreCanvas,
        xy: tuple[float, float],
        value: str,
        size: int,
        color: str = INK,
        anchor: str | None = None,
    ) -> None:
        draw.text(xy, value, self.renderer.font(size * draw.scale), color, anchor)

    def divider(self, draw: ScoreCanvas, y: int, title: str) -> None:
        draw.rounded_rectangle((32, y - 10, 37, y + 10), radius=2, fill=CYAN)
        self.text(draw, (49, y), title, 24, anchor="lm")
        end = 68 + round(draw.ink.textlength(title, font=self.renderer.font(24 * draw.scale)) / draw.scale)
        draw.line((end, y, 1168, y), fill="#526980", width=1)

    def card(self, draw: ScoreCanvas, item: RatedRecord | None, label: str, x: int, y: int) -> None:
        from .render import grade

        draw.panel((x, y, x + 366, y + 108), radius=17)
        if item is None:
            self.text(draw, (x + 183, y + 56), "暂无 PHI 成绩" if label.startswith("P") else "暂无成绩", 19, DIM, "mm")
        else:
            tint = TINTS[item.chart.level]
            cover = self.renderer.cover(item.song.id)
            if cover is not None:
                draw.art(cover, (x + 8, y + 8, x + 156, y + 100), radius=11)
            else:
                draw.rounded_rectangle((x + 8, y + 8, x + 155, y + 99), radius=11, fill=(*tint, 105))
                self.text(draw, (x + 82, y + 55), "暂无曲绘", 16, DIM, "mm")
            draw.rounded_rectangle((x + 14, y + 73, x + 89, y + 95), radius=6, fill=(11, 23, 39, 225))
            self.text(draw, (x + 52, y + 84), f"{item.chart.level} {item.chart.constant:.1f}", 13, anchor="mm")
            width = draw.ink.textlength(item.song.name, font=self.renderer.font(19 * draw.scale))
            title_size = 19 if width <= 181 * draw.scale else 16
            title = self.renderer.fit(draw.ink, item.song.name, 181 * draw.scale, title_size * draw.scale)
            self.text(draw, (x + 169, y + 13), title, title_size)
            self.text(draw, (x + 169, y + 36), f"{item.record.score:,}", 26, anchor="la")
            mark = grade(item)
            color = "#fff0a9" if mark == "PHI" else "#adf4ff" if mark in ("V", "FC") else INK
            self.text(draw, (x + 351, y + 47), mark, 17, color, "ra")
            draw.line((x + 169, y + 74, x + 351, y + 74), fill=(191, 227, 253, 66), width=1)
            self.text(draw, (x + 169, y + 80), f"{item.record.acc:.2f}%", 15, DIM)
            self.text(draw, (x + 351, y + 80), f"{item.rks:.2f} RKS", 15, CYAN, "ra")
        draw.rounded_rectangle((x + 14, y + 14, x + 56, y + 36), radius=6, fill=(12, 24, 41, 224))
        self.text(draw, (x + 35, y + 25), label, 12, INK, "mm")

    def header(self, draw: ScoreCanvas, save: Save, result: Best30, title: str, avatar: Image.Image | None) -> None:
        draw.panel((31, 25, 766, 167), tint=("#3e526f", "#1e304b"))
        draw.panel((783, 25, 1169, 167), tint=("#3d4e6a", "#1b2b44"))
        draw.art(avatar if avatar is not None else load_avatar(), (47, 42, 155, 150), radius=18)
        updated = datetime.fromisoformat(save.updated_at.replace("Z", "+00:00"))
        stamp = updated.astimezone(timezone(timedelta(hours=8))).strftime("%Y/%m/%d %H:%M")
        self.text(draw, (177, 42), title, 19, CYAN)
        self.text(draw, (177, 67), self.renderer.fit(draw.ink, save.nickname, 355 * draw.scale, 31 * draw.scale), 31)
        self.text(draw, (178, 120), f"{stamp} UTC+8   ·   课题 {save.summary.challenge}", 16, DIM)
        draw.line((551, 46, 551, 143), fill="#577188", width=1)
        self.text(draw, (734, 48), "计算 RKS", 15, DIM, "ra")
        self.text(draw, (734, 66), f"{result.rks:.4f}", 42, anchor="ra")
        self.text(draw, (734, 125), f"存档 {save.summary.rks:.4f}", 15, CYAN, "ra")
        for column, level in enumerate(("EZ", "HD", "IN", "AT")):
            cx = 889 + column * 72
            self.text(draw, (cx, 49), level, 16, CYAN, "mm")
            for row, values in enumerate((save.summary.cleared, save.summary.full_combo, save.summary.phi)):
                value = values[column] if column < len(values) else 0
                self.text(draw, (cx, 79 + row * 28), str(value), 17, anchor="mm")
        for row, label in enumerate(("通关", "FC", "PHI")):
            self.text(draw, (819, 79 + row * 28), label, 14, DIM, "mm")

    def analysis(self, draw: ScoreCanvas, result: Best30, y: int) -> None:
        self.divider(draw, y, "B30 数据分析")
        top, bottom = y + 45, y + 419
        draw.panel((32, top, 380, bottom))
        draw.panel((399, top, 1170, bottom))
        self.text(draw, (66, top + 30), "成绩构成", 25)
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
        self.text(draw, (439, top + 30), "等效 RKS 直方图", 26)
        self.text(draw, (1124, top + 25), "平均 RKS", 14, DIM, "ra")
        self.text(draw, (1124, top + 43), f"{result.rks:.4f}", 27, anchor="ra")
        values = [slot.value for slot in slots]
        low = max(0, math.floor((min(values) - 0.25) * 2) / 2)
        high = max(low + 1, math.ceil((max(values) + 0.15) * 2) / 2)
        gx, gy, gw, gh = 475, top + 106, 657, 210

        def coordinate(value: float) -> float:
            return gy + gh - (value - low) / (high - low) * gh

        for index in range(5):
            value = low + index * (high - low) / 4
            yy = coordinate(value)
            draw.line((gx, yy, gx + gw, yy), fill="#45617a", width=1)
            self.text(draw, (gx - 10, yy), f"{value:.2f}", 14, DIM, "rm")
        for index, slot in enumerate(slots):
            left = gx + index * gw / 30 + 2
            right = gx + (index + 1) * gw / 30 - 3
            color = INK if slot.group == "phi" else "#28bcdc"
            if slot.filled:
                draw.rectangle((left, coordinate(slot.value), right, gy + gh), fill=color)
            else:
                draw.rectangle((left, gy + gh - 3, right, gy + gh), fill="#69778a")
            self.text(draw, ((left + right) / 2, gy + gh + 15), slot.label, 11, DIM, "mm")
        average_y = coordinate(sum(values) / 30)
        draw.line((gx, average_y, gx + gw, average_y), fill="#fff59e", width=2)
        self.text(draw, (gx + gw - 3, average_y - 5), f"AVG {result.rks:.4f}", 14, "#fff59e", "rs")
        for left, label, color in ((590, "P1–P3", INK), (756, "B1–B27", "#28bcdc"), (942, "空位", "#69778a")):
            draw.rectangle((left, bottom - 27, left + 10, bottom - 17), fill=color)
            self.text(draw, (left + 17, bottom - 30), label, 15, DIM)

    def render(
        self, save: Save, result: Best30, title: str, profile: ChartProfile | None, avatar: Image.Image | None
    ) -> bytes:
        best_rows = max(1, math.ceil(len(result.best) / 3))
        after_best = 338 + best_rows * 132
        overflow_rows = math.ceil(len(result.overflow) / 3)
        analysis_y = after_best + (70 + overflow_rows * 132 if overflow_rows else 0) + 38
        profile_y = analysis_y + 461
        footer = profile_y + PROFILE_HEIGHT + 32 if profile is not None else analysis_y + 456
        height = footer + 94 + (30 if result.unknown else 0)
        artwork = self.renderer.cover(result.best[0].song.id) if result.best else None
        draw = ScoreCanvas(1200, height, artwork)
        self.header(draw, save, result, title, avatar)
        for index in range(3):
            self.card(
                draw, result.phi[index] if index < len(result.phi) else None, f"P{index + 1}", 25 + index * 392, 192
            )
        self.divider(draw, 313, "BEST 27")
        for index, item in enumerate(result.best):
            self.card(draw, item, f"B{index + 1}", 25 + index % 3 * 392, 338 + index // 3 * 132)
        if result.overflow:
            self.divider(draw, after_best + 17, "OVER FLOW")
            for index, item in enumerate(result.overflow):
                self.card(draw, item, f"#{index + 28}", 25 + index % 3 * 392, after_best + 70 + index // 3 * 132)
        self.analysis(draw, result, analysis_y)
        if profile is not None:
            ReportPainter(self.renderer).profile_section(draw, profile, profile_y)
        self.text(draw, (600, footer), BRAND_LINE, 24, anchor="mm")
        self.text(draw, (600, footer + 33), CREDIT_LINE, 16, DIM, "mm")
        missing = {
            item.song.id
            for item in result.phi + result.best + result.overflow
            if self.renderer.cover_path(item.song.id) is None
        }
        data = " ".join(
            f"{count}{unit}" for count, unit in reversed(list(zip(save.money, ("KB", "MB", "GB", "TB", "PB")))) if count
        )
        notes = ([f"DATA  {data}"] if data else []) + ([f"{len(missing)} 首歌曲暂缺曲绘"] if missing else [])
        if notes:
            self.text(draw, (600, footer + 61), "   ·   ".join(notes), 14, DIM, "mm")
        if result.unknown:
            self.text(
                draw,
                (600, height - 18),
                f"{len(result.unknown)} 个谱面缺少定数，计算结果不完整 · 请更新曲库",
                16,
                "#fff59e",
                "mm",
            )
        output = draw.output(B30_OUTPUT_WIDTH)
        png = self.renderer.encode(output)
        return self.renderer.encode(ImageOps.posterize(output, 7)) if len(png) > B30_PNG_TARGET else png
