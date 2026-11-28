from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image
from test_cloud_storage import StubCloud
from utils.avatars import AVATAR_SOURCE, score_avatar
from utils.catalog import Catalog
from utils.commands import Context, Controller, Settings
from utils.covers import COVER_SOURCE, ArtworkSource, CoverCache, CoverIndex, git_hash, load_cover_index
from utils.models import Save
from utils.service import PhiService
from utils.storage import Store


def test_cover_index_matches_the_shipped_catalog() -> None:
    assert load_cover_index().covers.keys() == Catalog.load().by_id.keys()


async def test_cover_fallback_validates_and_reuses_cache(tmp_path: Path) -> None:
    with BytesIO() as buffer:
        Image.new("RGB", (16, 9), "#007488").save(buffer, format="PNG")
        png = buffer.getvalue()
    song = "曲名.Author"
    index = CoverIndex(revision="test-revision", covers={song: git_hash(png)})
    hosts: list[str] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/illLow/曲名.Author.png")
        hosts.append(request.url.host)
        return httpx.Response(200, content=png if request.url.host == "cdn.jsdelivr.net" else b"invalid")

    source = ArtworkSource(COVER_SOURCE.repository, COVER_SOURCE.folder, lambda: index)
    cache = CoverCache(tmp_path, transport=httpx.MockTransport(respond), source=source)
    assert await cache.ensure([song, song, "unknown"]) == {song}
    assert cache.path(song).read_bytes() == png
    assert await cache.ensure([song]) == {song}
    assert hosts == ["raw.githubusercontent.com", "cdn.jsdelivr.net"]

    cache.path(song).write_bytes(b"partial download")
    assert await cache.ensure([song], verify_existing=True) == {song}
    assert cache.path(song).read_bytes() == png
    assert not list(tmp_path.glob("*.tmp"))


async def test_single_illustration_command_downloads_to_runtime_cache(tmp_path: Path, catalog: Catalog) -> None:
    with BytesIO() as buffer:
        Image.new("RGB", (16, 9), "#007488").save(buffer, format="PNG")
        png = buffer.getvalue()
    data = CoverIndex(revision="test-revision", covers={"song0": git_hash(png)})
    source = ArtworkSource(COVER_SOURCE.repository, COVER_SOURCE.folder, lambda: data)
    cache = CoverCache(
        tmp_path / "illLow", transport=httpx.MockTransport(lambda _: httpx.Response(200, content=png)), source=source
    )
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


async def test_save_avatar_resolves_upstream_alias_and_falls_back_to_game_default(tmp_path: Path, save: Save) -> None:
    with BytesIO() as buffer:
        Image.new("RGBA", (13, 13), (240, 132, 65, 200)).save(buffer, format="PNG")
        png = buffer.getvalue()
    index = CoverIndex(revision="test-revision", covers={name: git_hash(png) for name in ("Cipher1", "Introduction")})
    source = ArtworkSource(AVATAR_SOURCE.repository, AVATAR_SOURCE.folder, lambda: index)
    requested: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        return httpx.Response(200, content=png)

    cache = CoverCache(tmp_path, transport=httpx.MockTransport(respond), source=source)
    save.avatar = "Cipher : /2&//<|0"
    active = await score_avatar(save, cache)
    assert active is not None and active.getpixel((5, 5)) == (240, 132, 65, 200)
    assert (await score_avatar(save, cache)) is not None
    assert len(requested) == 1 and requested[0].endswith("/avatar/Cipher1.png")
    save.avatar = "https://unindexed.invalid/avatar.png"
    assert (await score_avatar(save, cache)) is not None
    assert len(requested) == 2 and requested[-1].endswith("/avatar/Introduction.png")
