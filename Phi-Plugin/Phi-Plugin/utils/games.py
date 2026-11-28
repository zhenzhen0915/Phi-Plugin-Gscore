"""Short-lived guessing sessions isolated by platform, bot and chat."""

import random
import time
from dataclasses import dataclass, field
from typing import Literal

from .catalog import Catalog, normalize
from .models import PhiError, Song


@dataclass
class Game:
    song: Song
    kind: Literal["tip", "letter", "cover", "fib"]
    expires_at: float
    hint_index: int = 1
    opened: set[str] = field(default_factory=set)
    attempts: int = 0

    @property
    def hints(self) -> list[str]:
        return [
            f"章节：{self.song.chapter}",
            f"BPM：{self.song.bpm}；时长：{self.song.length}",
            "定数：" + " / ".join(f"{c.level} {c.constant:.1f}" for c in self.song.charts),
            f"曲师：{self.song.composer}",
            f"首字符：{self.song.name[0]}",
        ]

    def masked(self) -> str:
        return "".join(char if not char.isalnum() or char.casefold() in self.opened else "□" for char in self.song.name)


class Games:
    def __init__(self, catalog: Catalog) -> None:
        self.catalog = catalog
        self.sessions: dict[str, Game] = {}

    def active(self, session: str) -> Game | None:
        if session not in self.sessions:
            return None
        game = self.sessions[session]
        if game.expires_at <= time.monotonic():
            del self.sessions[session]
            return None
        return game

    def start(
        self, session: str, kind: Literal["tip", "letter", "cover", "fib"], songs: list[Song] | None = None
    ) -> Game:
        if self.active(session) is not None:
            raise PhiError("本会话已有猜曲游戏，请先完成，或发送 phi ans 结束。")
        choices = songs if songs is not None else self.catalog.songs
        if not choices:
            raise PhiError("没有符合条件的曲目。")
        expired = [key for key, value in self.sessions.items() if value.expires_at <= time.monotonic()]
        for key in expired:
            del self.sessions[key]
        if len(self.sessions) >= 200:
            raise PhiError("当前游戏会话较多，请稍后重试。")
        game = Game(random.choice(choices), kind, time.monotonic() + 300)
        self.sessions[session] = game
        return game

    def finish(self, session: str) -> str:
        game = self.active(session)
        if game is None:
            raise PhiError("本会话没有进行中的游戏。")
        del self.sessions[session]
        return f"答案：{game.song.name} · {game.song.composer}"

    def guess(self, session: str, text: str) -> str | None:
        game = self.active(session)
        if game is None:
            return None
        exact = self.catalog.index[normalize(text)] if normalize(text) in self.catalog.index else []
        if not exact:
            return None
        if game.song in exact:
            return "答对了！" + self.finish(session)
        if game.kind != "fib":
            return "不是这首曲目，再试一次。"
        guess = exact[0]
        target_chart = next((c for c in game.song.charts if c.level == "IN"), None)
        guess_chart = next((c for c in guess.charts if c.level == "IN"), None)
        game.attempts += 1
        difficulty = "无 IN 谱面"
        if target_chart is not None and guess_chart is not None:
            arrow = "↑" if guess_chart.constant < target_chart.constant else "↓"
            difficulty = "✓" if guess_chart.constant == target_chart.constant else arrow
        feedback = (
            f"{guess.name}\n"
            f"章节 {'✓' if guess.chapter == game.song.chapter else '×'} | "
            f"曲师 {'✓' if guess.composer == game.song.composer else '×'} | "
            f"BPM {'✓' if guess.bpm == game.song.bpm else '×'} | IN 定数 {difficulty}"
        )
        return feedback + (
            "\n次数用完。" + self.finish(session) if game.attempts >= 10 else f"\n剩余 {10 - game.attempts} 次"
        )
