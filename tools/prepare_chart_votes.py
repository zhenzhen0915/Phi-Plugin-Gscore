"""Refresh the bundled snapshot from Kyou Station's public chart-tag counts."""

import csv
import json
import math
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, TypeAdapter

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "Phi-Plugin" / "Phi-Plugin" / "resources"
SITE = "https://kyou.net.cn"
LEVELS = ("EZ", "HD", "IN", "AT")
TITLE_OVERRIDES = {"TheMountainEater.PaulBazooka": "The Mountain Eater from MUSYNC"}


class SiteSong(BaseModel):
    id: str
    title: str = Field(alias="标题")
    difficulty: dict[str, float | str] = Field(alias="难度")


class SongList(BaseModel):
    data: list[SiteSong]


class TreeTag(BaseModel):
    id: int
    name: str
    parentIds: list[int]
    voteCount: int
    children: list["TreeTag"]


class BatchTag(BaseModel):
    tagId: int
    voteCount: int


class BatchChart(BaseModel):
    topTags: list[BatchTag]
    parentTagTotals: dict[int, int]


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def matching_songs(site_songs: list[SiteSong]) -> dict[str, dict[str, str]]:
    index: dict[str, list[SiteSong]] = defaultdict(list)
    for song in site_songs:
        index[normalize(song.title)].append(song)
    matched: dict[str, dict[str, str]] = {level: {} for level in LEVELS}
    with (RESOURCES / "info.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            song_id = row["id"]
            candidates = index[normalize(TITLE_OVERRIDES.get(song_id, row["song"]))]
            if len(candidates) > 1:
                candidates = [
                    song
                    for song in candidates
                    if all(
                        row[level]
                        and same_constant(row[level], song.difficulty.get(level.lower()))
                        or not row[level]
                        and not song.difficulty.get(level.lower())
                        for level in LEVELS
                    )
                ]
            if len(candidates) != 1:
                raise ValueError(f"Expected one Kyou chart match for {song_id}, found {len(candidates)}")
            (song,) = candidates
            for level in LEVELS:
                if row[level] and song.difficulty.get(level.lower()) not in (None, ""):
                    if song.id in matched[level]:
                        raise ValueError(f"Duplicate Kyou chart match for {song_id} {level}")
                    matched[level][song.id] = song_id
    return matched


def same_constant(constant: str, other: float | str | None) -> bool:
    return other not in (None, "") and other is not None and math.isclose(float(constant), float(other))


def tree(client: httpx.Client, params: dict[str, str] | None = None) -> list[TreeTag]:
    response = client.get("/api/tags/tree", params=params)
    response.raise_for_status()
    return TypeAdapter(list[TreeTag]).validate_json(response.content)


def main() -> None:
    with httpx.Client(base_url=SITE, timeout=20) as client:
        index = client.get("/api/songs/songlist")
        index.raise_for_status()
        matched = matching_songs(SongList.model_validate_json(index.content).data)
        categories = tree(client)
        parents = {item.id: item.name for item in categories}
        labels = {item.id: item for parent in categories for item in parent.children}
        tags = {item.name: [parents[parent] for parent in item.parentIds] for item in labels.values()}
        votes: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
        for level, ids in matched.items():
            response = client.post(
                "/api/tags/top-batch",
                json={"songIds": list(ids), "difficulty": level.lower(), "limitPerSong": len(labels)},
            )
            response.raise_for_status()
            charts = TypeAdapter(dict[str, BatchChart]).validate_json(response.content)
            if charts.keys() != ids.keys():
                raise ValueError(f"Incomplete Kyou batch for {level}")
            for site_id, chart in charts.items():
                counts = {item.tagId: item.voteCount for item in chart.topTags if item.voteCount}
                totals: Counter[int] = Counter()
                for tag, count in counts.items():
                    for parent in labels[tag].parentIds:
                        totals[parent] += count
                if totals != Counter(chart.parentTagTotals):
                    full = tree(client, {"songId": site_id, "difficulty": level.lower()})
                    counts = {item.id: item.voteCount for parent in full for item in parent.children if item.voteCount}
                if counts:
                    votes[ids[site_id]][level] = {labels[tag].name: count for tag, count in counts.items()}
    if not votes:
        raise ValueError("Kyou returned no votes")
    as_of = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    output = {"as_of": as_of, "tags": tags, "votes": votes}
    (RESOURCES / "chart_votes.json").write_text(
        json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{sum(map(len, votes.values()))} charts with votes across {len(votes)} songs")


if __name__ == "__main__":
    main()
