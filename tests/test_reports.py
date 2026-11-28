from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from test_cloud_storage import StubCloud
from utils.catalog import Catalog
from utils.commands import Context, Controller, Settings
from utils.models import Record, Save
from utils.profile import DIMENSIONS, TagVotes, chart_profile, load_votes
from utils.rating import best30, rate_records
from utils.render import Renderer
from utils.save_diff import save_changes
from utils.service import PhiService
from utils.storage import Store


def test_save_changes_include_new_records_and_independent_board_exits(catalog: Catalog, save: Save) -> None:
    new = save.model_copy(deep=True)
    new.records[-1].acc, new.records[-1].score, new.records[-1].fc = 100, 1_000_000, True
    new.records.append(Record(song_id="new-song", level="AT", score=950_000, acc=96, fc=False))
    new.records.pop(3)
    before = save.model_copy(update={"records": save.records[:-1]})
    changes = {item.song_id: item for item in save_changes(before, new, catalog)}
    assert changes["song39"].status == "进入榜单"
    assert changes["song0"].status == "退出榜单"
    assert changes["song0"].old_positions.phi == 3
    assert changes["song0"].new_positions.best is not None
    assert any(item.old_positions.best and item.new_positions.best is None for item in changes.values())
    assert changes["song3"].status == "成绩移除"
    assert changes["new-song"].constant is None
    assert len(changes) == 5


def test_profile_uses_vote_share_and_marks_short_samples(catalog: Catalog, save: Save) -> None:
    for i, song in enumerate(catalog.songs[:3]):
        song.charts[0].constant = 15 + i
    rated, _ = rate_records(save.records[:3], catalog)
    votes = TagVotes(
        as_of=date(2026, 11, 28),
        tags={"慢流速": ["读谱"], "楼梯": ["多指"], "锁手": ["拆谱"]},
        votes={
            "song0": {"IN": {"慢流速": 1, "楼梯": 3}},
            "song1": {"IN": {"慢流速": 1, "楼梯": 1}},
            "song2": {"IN": {"慢流速": 3, "楼梯": 1, "锁手": 1}},
        },
    )
    result = chart_profile(rated, votes)
    by_dimension = {metric.name: metric for metric in result.dimensions}
    assert result.eligible == result.covered == 3
    assert result.votes == 11
    assert by_dimension["读谱"].rks == pytest.approx((15 * 0.25 + 16 * 0.5 + 17 * 0.6) / 1.35)
    assert by_dimension["拆谱"].rks == pytest.approx(17)
    assert by_dimension["拆谱"].charts == 1
    assert by_dimension["硬抗"].rks is None
    assert [tag.name for tag in result.strong] == ["慢流速"]
    assert [tag.name for tag in result.weak] == ["楼梯"]


def test_bundled_votes_match_catalog() -> None:
    catalog = Catalog.load()
    data = load_votes()
    assert len(data.votes) > 200
    for song_id, charts in data.votes.items():
        for level, tags in charts.items():
            assert catalog.chart(song_id, level) is not None
            assert tags.keys() <= data.tags.keys()


async def test_b30_command_draws_radar_below_the_existing_analysis(
    tmp_path: Path, catalog: Catalog, save: Save, monkeypatch: pytest.MonkeyPatch
) -> None:
    vote_data = TagVotes(
        as_of=date(2026, 11, 28),
        tags={"综合配置": list(DIMENSIONS)},
        votes={record.song_id: {"IN": {"综合配置": 3}} for record in save.records[:3]},
    )
    monkeypatch.setattr("utils.commands.load_votes", lambda: vote_data)
    service = PhiService(Store(tmp_path), StubCloud([save]))
    await service.bind("fixture", "a" * 25, "cn")
    controller = Controller(service, catalog, Settings())
    images: list[bytes] = []

    async def send(message: str | bytes) -> None:
        assert isinstance(message, bytes)
        images.append(message)

    await controller.dispatch("b30", "", Context("fixture", "fixture", True), send)
    (png,) = images
    baseline = Renderer().best30(save, best30(save, catalog))
    with Image.open(BytesIO(png)) as actual, Image.open(BytesIO(baseline)) as before:
        assert actual.width == before.width
        assert actual.height > before.height + 500
        chart = actual.crop((40, actual.height - 560, 590, actual.height - 180))
        colors = chart.getcolors(maxcolors=chart.width * chart.height)
        assert colors and any(color == (227, 255, 255) for _, color in colors)


async def test_update_replies_with_paginated_images_and_preserves_history(
    tmp_path: Path, catalog: Catalog, save: Save
) -> None:
    new = save.model_copy(deep=True)
    for record in new.records[:13]:
        record.fc = not record.fc
    service = PhiService(Store(tmp_path), StubCloud([save, new, new]))
    await service.bind("user", "a" * 25, "cn")
    app = Controller(service, catalog, Settings(update_cooldown=0))
    ctx = Context("user", "direct", True)
    replies: list[str | bytes] = []

    async def send(message: str | bytes) -> None:
        replies.append(message)

    await app.dispatch("更新存档", "", ctx, send)
    assert len(replies) == 2
    await app.dispatch("update", "", ctx, send)
    assert len(replies) == 3
    await app.dispatch("谱面实力分析", "", ctx, send)
    assert len(replies) == 4
    assert (await service.account("user")).previous == save
    for response in replies:
        assert isinstance(response, bytes)
        with Image.open(BytesIO(response)) as image:
            assert image.format == "PNG" and image.width == 1080
    assert replies[1] != replies[2]
