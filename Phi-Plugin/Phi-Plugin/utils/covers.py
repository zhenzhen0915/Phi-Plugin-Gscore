"""Fetch and cache the upstream curve illustrations in the bundled index."""

import asyncio
import hashlib
import tempfile
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from urllib.parse import quote

import httpx
from pydantic import BaseModel

from .catalog import RESOURCE_PATH

REPOSITORY = "Catrong/phi-plugin-ill"


class CoverIndex(BaseModel):
    revision: str
    covers: dict[str, str]


@cache
def load_cover_index() -> CoverIndex:
    return CoverIndex.model_validate_json((RESOURCE_PATH / "cover_index.json").read_bytes())


@dataclass(frozen=True)
class ArtworkSource:
    repository: str
    folder: str
    load_index: Callable[[], CoverIndex]


COVER_SOURCE = ArtworkSource(REPOSITORY, "illLow", load_cover_index)


def git_hash(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


class CoverCache:
    def __init__(
        self,
        directory: Path,
        proxy: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        *,
        source: ArtworkSource = COVER_SOURCE,
    ) -> None:
        self.directory = directory
        self.proxy = proxy
        self.transport = transport
        self.source = source
        self.slots = asyncio.Semaphore(6)
        self.retry_at: dict[str, float] = {}

    def path(self, song_id: str) -> Path:
        return self.directory / f"{song_id}.png"

    def install(self, song_id: str, content: bytes, expected: str) -> bool:
        if git_hash(content) != expected:
            return False
        self.directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.directory, suffix=".tmp", delete=False) as out:
            temporary = Path(out.name)
        try:
            temporary.write_bytes(content)
            temporary.replace(self.path(song_id))
        finally:
            temporary.unlink(missing_ok=True)
        return True

    def existing(self, songs: dict[str, str], verify: bool) -> set[str]:
        return {
            song_id
            for song_id, expected in songs.items()
            if (path := self.path(song_id)).is_file() and (not verify or git_hash(path.read_bytes()) == expected)
        }

    async def download(self, song_id: str, expected: str, revision: str, client: httpx.AsyncClient) -> bool:
        path = f"{self.source.folder}/{quote(song_id, safe='')}.png"
        repository = self.source.repository
        urls = (
            f"https://raw.githubusercontent.com/{repository}/{revision}/{path}",
            f"https://cdn.jsdelivr.net/gh/{repository}@{revision}/{path}",
        )
        async with self.slots:
            for url in urls:
                try:
                    response = await client.get(url)
                except httpx.RequestError:
                    continue
                if response.is_success:
                    try:
                        if await asyncio.to_thread(self.install, song_id, response.content, expected):
                            return True
                    except OSError:
                        break
            self.retry_at[song_id] = time.monotonic() + 60
            return False

    async def ensure(
        self, songs: Iterable[str], *, budget: float | None = 10, verify_existing: bool = False
    ) -> set[str]:
        index = self.source.load_index()
        wanted = {song_id: index.covers[song_id] for song_id in dict.fromkeys(songs) if song_id in index.covers}
        ready = await asyncio.to_thread(self.existing, wanted, verify_existing)
        now = time.monotonic()
        missing = {
            song_id: expected
            for song_id, expected in wanted.items()
            if song_id not in ready and self.retry_at.get(song_id, 0) <= now
        }
        if not missing:
            return ready

        async with httpx.AsyncClient(
            proxy=self.proxy, transport=self.transport, timeout=5, follow_redirects=True
        ) as client:

            async def collect(song_id: str, expected: str) -> None:
                if await self.download(song_id, expected, index.revision, client):
                    ready.add(song_id)

            try:
                async with asyncio.timeout(budget):
                    await asyncio.gather(*(collect(song_id, expected) for song_id, expected in missing.items()))
            except TimeoutError:
                pass
        return ready
