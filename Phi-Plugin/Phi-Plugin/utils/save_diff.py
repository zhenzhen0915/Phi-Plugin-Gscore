"""Changes between two cloud saves, keyed by song and difficulty."""

from dataclasses import dataclass

from .catalog import Catalog
from .models import Best30, Level, Record, Save
from .rating import best30, chart_rks

ChartKey = tuple[str, Level]


@dataclass(frozen=True)
class Positions:
    best: int | None = None
    phi: int | None = None

    def entered_from(self, before: "Positions") -> bool:
        return (self.best is not None and before.best is None) or (self.phi is not None and before.phi is None)

    def labels(self) -> str:
        labels = [f"{prefix}{rank}" for prefix, rank in (("B", self.best), ("P", self.phi)) if rank is not None]
        return " / ".join(labels) or "—"


@dataclass(frozen=True)
class ChartChange:
    song_id: str
    level: Level
    name: str
    constant: float | None
    before: Record | None
    after: Record | None
    old_positions: Positions
    new_positions: Positions

    @property
    def status(self) -> str:
        if self.old_positions.entered_from(self.new_positions):
            return "退出榜单"
        if self.after is None:
            return "成绩移除"
        if self.new_positions.entered_from(self.old_positions):
            return "进入榜单"
        return "新增成绩" if self.before is None else "成绩变化"

    def rks(self, record: Record | None) -> float | None:
        return chart_rks(record.acc, self.constant) if record is not None and self.constant is not None else None


def positions(result: Best30) -> dict[ChartKey, Positions]:
    best: dict[ChartKey, int] = {(item.song.id, item.chart.level): rank for rank, item in enumerate(result.best, 1)}
    phi: dict[ChartKey, int] = {(item.song.id, item.chart.level): rank for rank, item in enumerate(result.phi, 1)}
    return {key: Positions(best.get(key), phi.get(key)) for key in best.keys() | phi.keys()}


def save_changes(before: Save, after: Save, catalog: Catalog) -> list[ChartChange]:
    old_records: dict[ChartKey, Record] = {
        (item.song_id.removesuffix(".0"), item.level): item for item in before.records
    }
    new_records: dict[ChartKey, Record] = {
        (item.song_id.removesuffix(".0"), item.level): item for item in after.records
    }
    old_ranks = positions(best30(before, catalog))
    new_ranks = positions(best30(after, catalog))
    changes: list[ChartChange] = []
    for key in old_records.keys() | new_records.keys():
        old, new = old_records.get(key), new_records.get(key)
        old_rank, new_rank = old_ranks.get(key, Positions()), new_ranks.get(key, Positions())
        if old == new and not (old_rank.entered_from(new_rank) or new_rank.entered_from(old_rank)):
            continue
        song_id, level = key
        chart = catalog.chart(song_id, level)
        song = catalog.by_id.get(chart.song_id if chart is not None else song_id)
        changes.append(
            ChartChange(
                song_id,
                level,
                song.name if song else song_id,
                chart.constant if chart else None,
                old,
                new,
                old_rank,
                new_rank,
            )
        )
    return sorted(
        changes,
        key=lambda item: (
            item.status != "进入榜单",
            item.status != "退出榜单",
            item.new_positions.best or item.old_positions.best or 28,
            -(item.rks(item.after or item.before) or 0),
            item.song_id,
            item.level,
        ),
    )
