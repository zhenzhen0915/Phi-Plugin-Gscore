"""Validated cloud and local data contracts."""

from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["EZ", "HD", "IN", "AT", "LEGACY"]
LEVELS: tuple[Level, ...] = ("EZ", "HD", "IN", "AT", "LEGACY")


class PhiError(Exception):
    """An expected failure that can be safely shown to a player."""


class Chart(BaseModel):
    song_id: str
    level: Level
    constant: float = Field(ge=0, le=20)
    charter: str = ""


class Song(BaseModel):
    id: str
    name: str
    composer: str
    illustrator: str
    bpm: str = ""
    length: str = ""
    chapter: str = ""
    charts: list[Chart]
    aliases: list[str] = Field(default_factory=list)


class Record(BaseModel):
    song_id: str
    level: Level
    score: int = Field(ge=0, le=1_000_000)
    acc: float = Field(ge=0, le=100, allow_inf_nan=False)
    fc: bool


class Summary(BaseModel):
    save_version: int
    challenge: int
    rks: float = Field(ge=0, allow_inf_nan=False)
    game_version: int
    avatar: str
    cleared: list[int]
    full_combo: list[int]
    phi: list[int]


class Save(BaseModel):
    nickname: str
    updated_at: str
    summary: Summary
    records: list[Record]
    intro: str = ""
    avatar: str = ""
    background: str = ""
    money: list[int] = Field(default_factory=list)


class RatedRecord(BaseModel):
    record: Record
    song: Song
    chart: Chart
    rks: float


class Best30(BaseModel):
    phi: list[RatedRecord]
    best: list[RatedRecord]
    overflow: list[RatedRecord] = Field(default_factory=list)
    unknown: list[str] = Field(default_factory=list)
    rks: float


class Suggestion(BaseModel):
    song: Song
    chart: Chart
    current_acc: float
    target_acc: float
    gain: float


class CloudUser(BaseModel):
    objectId: str
    nickname: str = "Phigros Player"


class CloudFile(BaseModel):
    url: str


class CloudDate(BaseModel):
    iso: str


class CloudSave(BaseModel):
    gameFile: CloudFile | None = None
    summary: str
    modifiedAt: CloudDate


class CloudSaves(BaseModel):
    results: list[CloudSave]


class SongExtra(BaseModel):
    bpm: str | float | int = ""
    length: str = ""
    chapter: str = ""
