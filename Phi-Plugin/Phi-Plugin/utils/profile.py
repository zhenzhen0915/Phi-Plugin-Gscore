"""Estimate chart strengths from the player's RKS and public chart-tag votes."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import cache

from pydantic import BaseModel, PositiveInt

from .catalog import RESOURCE_PATH
from .models import Level, RatedRecord

DIMENSIONS = ("读谱", "硬抗", "拆谱", "定位", "多指")
MIN_RKS = 0.5
MIN_CHARTS = 3
BEST_CHARTS = 8


class TagVotes(BaseModel):
    as_of: date
    tags: dict[str, list[str]]
    votes: dict[str, dict[Level, dict[str, PositiveInt]]]


@dataclass(frozen=True)
class ProfileMetric:
    name: str
    rks: float | None
    charts: int


@dataclass(frozen=True)
class ChartProfile:
    dimensions: list[ProfileMetric]
    strong: list[ProfileMetric]
    weak: list[ProfileMetric]
    eligible: int
    covered: int
    votes: int
    as_of: date


@cache
def load_votes() -> TagVotes:
    return TagVotes.model_validate_json((RESOURCE_PATH / "chart_votes.json").read_bytes())


def metric(name: str, samples: list[tuple[float, float]], minimum: int = MIN_CHARTS) -> ProfileMetric:
    if len(samples) < minimum:
        return ProfileMetric(name, None, len(samples))
    best = samples[:BEST_CHARTS]
    average = sum(rks * weight for rks, weight in best) / sum(weight for _, weight in best)
    return ProfileMetric(name, average, len(best))


def chart_profile(rated: list[RatedRecord], data: TagVotes) -> ChartProfile:
    samples: dict[str, list[tuple[float, float]]] = defaultdict(list)
    eligible = sorted((item for item in rated if item.rks >= MIN_RKS), key=lambda item: item.rks, reverse=True)
    covered = votes = 0
    for item in eligible:
        tags = data.votes.get(item.song.id, {}).get(item.chart.level, {})
        total = sum(tags.values())
        if not total:
            continue
        covered += 1
        votes += total
        parents: dict[str, int] = defaultdict(int)
        for name, count in tags.items():
            samples[name].append((item.rks, count / total))
            for dimension in data.tags[name]:
                parents[dimension] += count
        for name, count in parents.items():
            samples[name].append((item.rks, count / total))

    dimensions = [metric(name, samples[name], minimum=1) for name in DIMENSIONS]
    labels = [metric(name, samples[name]) for name in data.tags]
    ranked = sorted(
        ((round(item.rks, 2), item.name, item) for item in labels if item.rks is not None),
        key=lambda entry: entry[:2],
    )
    midpoint = (ranked[0][0] + ranked[-1][0]) / 2 if ranked else 0
    strong = [item for value, _, item in reversed(ranked) if value > midpoint][:3]
    weak = [item for value, _, item in ranked if value < midpoint][:3]
    return ChartProfile(dimensions, strong, weak, len(eligible), covered, votes, data.as_of)
