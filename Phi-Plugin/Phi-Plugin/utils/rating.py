"""RKS, Best27 + Phi3, and whole-B30-aware recommendations."""

import math
from dataclasses import dataclass
from typing import Literal

from .catalog import Catalog
from .models import Best30, RatedRecord, Record, Save, Suggestion


@dataclass(frozen=True)
class RKSSlot:
    label: str
    value: float
    group: Literal["phi", "best"]
    filled: bool


def rks_distribution(result: Best30) -> list[RKSSlot]:
    slots: list[RKSSlot] = []
    for group, records, count, prefix in (("phi", result.phi, 3, "P"), ("best", result.best, 27, "B")):
        for index in range(count):
            item = records[index] if index < len(records) else None
            slots.append(
                RKSSlot(
                    label=f"{prefix}{index + 1}",
                    value=item.rks if item is not None else 0,
                    group="phi" if group == "phi" else "best",
                    filled=item is not None,
                )
            )
    return slots


def chart_rks(acc: float, constant: float) -> float:
    if not 0 <= acc <= 100 or not math.isfinite(acc) or constant < 0 or not math.isfinite(constant):
        raise ValueError("ACC / 定数超出有效范围")
    return 0 if acc < 70 else constant * ((acc - 55) / 45) ** 2


def rate_records(records: list[Record], catalog: Catalog) -> tuple[list[RatedRecord], list[str]]:
    rated: list[RatedRecord] = []
    unknown: set[str] = set()
    for record in records:
        chart = catalog.chart(record.song_id, record.level)
        if chart is None:
            unknown.add(f"{record.song_id} [{record.level}]")
        else:
            rated.append(
                RatedRecord(
                    record=record,
                    song=catalog.by_id[chart.song_id],
                    chart=chart,
                    rks=chart_rks(record.acc, chart.constant),
                )
            )
    rated.sort(key=lambda r: (-r.rks, -r.record.acc, -r.record.score, r.song.id, r.chart.level))
    return rated, sorted(unknown)


def best30(save: Save, catalog: Catalog, overflow: int = 0) -> Best30:
    rated, unknown = rate_records(save.records, catalog)
    phi = [r for r in rated if r.record.acc == 100][:3]
    best = rated[:27]
    return Best30(
        phi=phi,
        best=best,
        overflow=rated[27 : 27 + overflow],
        unknown=unknown,
        rks=(sum(r.rks for r in phi) + sum(r.rks for r in best)) / 30,
    )


def suggestions(save: Save, catalog: Catalog, gain: float = 0.01, limit: int = 15) -> list[Suggestion]:
    rated, _ = rate_records(save.records, catalog)
    base = best30(save, catalog).rks
    current = {(r.record.song_id, r.record.level): r for r in rated}
    results: list[Suggestion] = []
    for song in catalog.songs:
        for chart in song.charts:
            key = (song.id, chart.level)
            acc = current[key].record.acc if key in current else 0.0
            if acc == 100:
                continue
            other = [r for r in rated if (r.record.song_id, r.record.level) != key]
            best_values = sorted((r.rks for r in other), reverse=True)
            phi_values = sorted((r.rks for r in other if r.record.acc == 100), reverse=True)

            def simulated(target: float) -> float:
                value = chart_rks(target, chart.constant)
                best_sum = sum(best_values[:26]) + max(value, best_values[26] if len(best_values) > 26 else 0)
                phi_sum = sum(sorted(phi_values + ([value] if target == 100 else []), reverse=True)[:3])
                return (best_sum + phi_sum) / 30

            if simulated(100) + 1e-10 < base + gain:
                continue
            low, high = max(70.0, acc), 100.0
            for _ in range(35):
                middle = (low + high) / 2
                if simulated(middle) >= base + gain:
                    high = middle
                else:
                    low = middle
            target_acc = min(100.0, math.ceil(high * 100 - 1e-8) / 100)
            results.append(
                Suggestion(
                    song=song, chart=chart, current_acc=acc, target_acc=target_acc, gain=simulated(target_acc) - base
                )
            )
    return sorted(results, key=lambda s: (s.target_acc - s.current_acc, s.target_acc, -s.chart.constant))[:limit]
