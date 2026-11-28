from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image
from test_cloud_storage import StubCloud
from utils import covers
from utils.catalog import Catalog
from utils.commands import Context, Controller, Settings
from utils.covers import CoverCache, CoverIndex, git_hash, load_cover_index
from utils.service import PhiService
from utils.storage import Store


def test_cover_index_matches_the_shipped_catalog() -> None:
    assert load_cover_index().covers.keys() == Catalog.load().by_id.keys()


async def test_cover_fallback_validates_and_reuses_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with BytesIO() as buffer:
        Image.new("RGB", (16, 9), "#007488").save(buffer, format="PNG")
        png = buffer.getvalue()
    song = "曲名.Author"
    index = CoverIndex(revision="test-revision", covers={song: git_hash(png)})
    monkeypatch.setattr(covers, "load_cover_index", lambda: index)
    hosts: list[str] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/illLow/曲名.Author.png")
        hosts.append(request.url.host)
        return httpx.Response(200, content=png if request.url.host == "cdn.jsdelivr.net" else b"invalid")

    cache = CoverCache(tmp_path, transport=httpx.MockTransport(respond))
    assert await cache.ensure([song, song, "unknown"]) == {song}
    assert cache.path(song).read_bytes() == png
    assert await cache.ensure([song]) == {song}
    assert hosts == ["raw.githubusercontent.com", "cdn.jsdelivr.net"]

    cache.path(song).write_bytes(b"partial download")
    assert await cache.ensure([song], verify_existing=True) == {song}
    assert cache.path(song).read_bytes() == png
    assert not list(tmp_path.glob("*.tmp"))


async def test_single_illustration_command_downloads_to_runtime_cache(
    tmp_path: Path, catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    with BytesIO() as buffer:
        Image.new("RGB", (16, 9), "#007488").save(buffer, format="PNG")
        png = buffer.getvalue()
    data = CoverIndex(revision="test-revision", covers={"song0": git_hash(png)})
    monkeypatch.setattr(covers, "load_cover_index", lambda: data)
    cache = CoverCache(tmp_path / "illLow", transport=httpx.MockTransport(lambda _: httpx.Response(200, content=png)))
    app = Controller(PhiService(Store(tmp_path / "accounts"), StubCloud([])), catalog, Settings(), cache)
    replies: list[str | bytes] = []

    async def send(message: str | bytes) -> None:
        replies.append(message)

    await app.dispatch("ill", catalog.songs[0].name, Context("fixture", "fixture", True), send)
    (reply,) = replies
    assert isinstance(reply, bytes)
    with Image.open(BytesIO(reply)) as image:
        assert image.format == "PNG" and image.size == (16, 9)
    assert cache.path("song0").read_bytes() == png
