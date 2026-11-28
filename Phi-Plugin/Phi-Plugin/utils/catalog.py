"""Song metadata and exact/ambiguous alias lookup."""

import csv
import json
import unicodedata
from pathlib import Path

import yaml
from pydantic import TypeAdapter

from .models import LEVELS, Chart, PhiError, Song, SongExtra

RESOURCE_PATH = Path(__file__).resolve().parents[1] / "resources"


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


class Catalog:
    def __init__(self, songs: list[Song]) -> None:
        self.songs = songs
        self.by_id = {song.id: song for song in songs}
        self.index: dict[str, list[Song]] = {}
        for song in songs:
            for alias in (song.id, song.name, *song.aliases):
                key = normalize(alias)
                if key not in self.index:
                    self.index[key] = []
                if song not in self.index[key]:
                    self.index[key].append(song)

    @classmethod
    def load(cls, resource_path: Path = RESOURCE_PATH) -> "Catalog":
        extras = TypeAdapter(dict[str, SongExtra]).validate_json((resource_path / "infolist.json").read_bytes())
        aliases = TypeAdapter(dict[str, list[str]]).validate_python(
            yaml.load(
                (resource_path / "nicklist.yaml").read_text(encoding="utf-8").replace("\t", " "), Loader=yaml.BaseLoader
            )
        )
        songs: list[Song] = []
        with (resource_path / "info.csv").open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file, delimiter="\t"):
                song_id = row["id"]
                extra = extras[song_id] if song_id in extras else SongExtra()
                names = aliases[song_id] if song_id in aliases else []
                if row["song"] in aliases:
                    names = names + aliases[row["song"]]
                songs.append(
                    Song(
                        id=song_id,
                        name=row["song"],
                        composer=row["composer"],
                        illustrator=row["illustrator"],
                        bpm=str(extra.bpm),
                        length=extra.length,
                        chapter=extra.chapter,
                        aliases=names,
                        charts=[
                            Chart(song_id=song_id, level=level, constant=float(row[level]), charter=row[f"{level}C"])
                            for level in LEVELS[:4]
                            if row[level]
                        ],
                    )
                )
        return cls(songs)

    def search(self, query: str) -> list[Song]:
        key = normalize(query.removesuffix(".0"))
        if not key:
            return []
        if key in self.index:
            return self.index[key]
        return [s for s in self.songs if key in normalize(s.name) or any(key in normalize(a) for a in s.aliases)]

    def resolve(self, query: str) -> Song:
        results = self.search(query)
        if not results:
            raise PhiError("未找到曲目，请输入曲名、曲目 ID 或别名。")
        if len(results) > 1:
            choices = "\n".join(f"{song.name} · {song.id}" for song in results[:10])
            raise PhiError(f"匹配到多个曲目，请使用完整曲名或 ID：\n{choices}")
        return results[0]

    def chart(self, song_id: str, level: str) -> Chart | None:
        song_id = song_id.removesuffix(".0")
        if song_id not in self.by_id:
            return None
        return next((c for c in self.by_id[song_id].charts if c.level == level), None)

    def snapshot(self) -> str:
        return json.dumps({"songs": len(self.songs), "charts": sum(len(s.charts) for s in self.songs)})
