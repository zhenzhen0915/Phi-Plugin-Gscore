import math
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from test_cloud_storage import StubCloud
from utils.catalog import Catalog
from utils.commands import Context, Controller, Settings, random_challenge
from utils.models import PhiError, Save
from utils.service import PhiService
from utils.storage import Store


def test_upstream_catalog_and_aliases_load() -> None:
    catalog = Catalog.load()
    assert len(catalog.songs) == 327
    assert sum(len(s.charts) for s in catalog.songs) == 1037
    assert catalog.resolve("rrharil").name == "Rrhar'il"
    assert catalog.resolve("Credits.Frums.0").name == "Credits"


def test_ambiguous_aliases_require_disambiguation(catalog: Catalog) -> None:
    for song in catalog.songs[:2]:
        song.aliases.append("same")
    updated = Catalog(catalog.songs)
    with pytest.raises(PhiError, match="多个"):
        updated.resolve("same")


async def test_group_bind_is_rejected_without_saving_or_echoing_token(
    tmp_path: Path, catalog: Catalog, save: Save
) -> None:
    app = Controller(PhiService(Store(tmp_path), StubCloud([save])), catalog, Settings())
    replies: list[str | bytes] = []

    async def send(value: str | bytes) -> None:
        replies.append(value)

    await app.dispatch("绑定", "a" * 25, Context("user", "group", False), send)
    assert len(replies) == 1
    assert "私聊" in str(replies[0])
    assert "a" * 25 not in str(replies[0])
    assert not list(tmp_path.glob("*.bin"))


async def test_help_is_a_png_without_an_account(tmp_path: Path, catalog: Catalog) -> None:
    app = Controller(PhiService(Store(tmp_path), StubCloud([])), catalog, Settings())
    replies: list[str | bytes] = []

    async def send(value: str | bytes) -> None:
        replies.append(value)

    await app.dispatch("帮助", "", Context("user", "group", False), send)
    assert len(replies) == 1
    png = replies[0]
    assert isinstance(png, bytes)
    with Image.open(BytesIO(png)) as image:
        assert image.format == "PNG"
        assert image.width == 1280
        assert image.height > 1500
    assert not list(tmp_path.glob("*.bin"))


async def test_bound_commands_and_invalid_arguments(tmp_path: Path, catalog: Catalog, save: Save) -> None:
    service = PhiService(Store(tmp_path), StubCloud([save]))
    app = Controller(service, catalog, Settings())
    replies: list[str | bytes] = []

    async def send(value: str | bytes) -> None:
        replies.append(value)

    context = Context("user", "direct", True)
    await app.dispatch("#phibind", "a" * 25, context, send)
    for command, arguments in (
        ("info", ""),
        ("best", "3"),
        ("score", "Zero IN"),
        ("suggest", "0.01"),
        ("list", "-dif 15-16 -acc 98-100 IN FC"),
        ("lmtacc", "98"),
        ("data", ""),
        ("song", "Zero"),
        ("chart", "Zero IN"),
        ("alias", "Zero"),
        ("table", "15-16 IN"),
        ("rand", "15-16 IN"),
        ("search", "bpm 170-190"),
    ):
        await app.dispatch(command, arguments, context, send)
    assert len(replies) == 14
    for command, arguments in (
        ("best", "nan"),
        ("suggest", "nan"),
        ("list", "-acc"),
        ("rand", "99"),
        ("lmtacc", "101"),
    ):
        await app.dispatch(command, arguments, context, send)
    assert len(replies) == 19
    assert all(isinstance(reply, str) and "a" * 25 not in reply for reply in replies)


async def test_games_are_isolated_and_ordinary_messages_are_silent(
    tmp_path: Path, catalog: Catalog, save: Save
) -> None:
    app = Controller(PhiService(Store(tmp_path), StubCloud([save])), catalog, Settings())
    replies: list[str | bytes] = []

    async def send(value: str | bytes) -> None:
        replies.append(value)

    a, b = Context("user1", "group1", False), Context("user2", "group2", False)
    app.games.start(a.session, "tip", [catalog.songs[0]])
    await app.passive("hello world", a, send)
    await app.passive("Zero", b, send)
    assert replies == []
    await app.passive("Zero", a, send)
    assert "答对" in str(replies[0])
    assert app.games.active(a.session) is None


def test_expired_games_are_removed(catalog: Catalog, tmp_path: Path, save: Save) -> None:
    app = Controller(PhiService(Store(tmp_path), StubCloud([save])), catalog, Settings())
    game = app.games.start("group", "letter")
    game.expires_at = 0
    assert app.games.active("group") is None


@pytest.mark.parametrize("target", [30, 40, 45, 48])
def test_challenge_has_distinct_songs_and_exact_total(target: int) -> None:
    challenge = random_challenge(Catalog.load(), target)
    assert len({song.id for song, _ in challenge}) == 3
    assert sum(math.floor(chart.constant) for _, chart in challenge) == target
