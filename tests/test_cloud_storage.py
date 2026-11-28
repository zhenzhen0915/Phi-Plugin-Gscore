import asyncio
import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from conftest import archive_bytes
from utils import cloud
from utils.cloud import CloudClient
from utils.models import PhiError, Save
from utils.service import PhiService
from utils.storage import Store

TOKEN = "a" * 25


async def public_url(url: str) -> None:
    assert url.startswith("https://")


def test_token_is_validated_before_network() -> None:
    for token in ("a" * 24, "a" * 26, "!" * 25, "\n" + TOKEN):
        with pytest.raises(PhiError):
            cloud.validate_token(token)


@pytest.mark.parametrize("region", ["cn", "gb"])
async def test_latest_cloud_file_is_used_without_leaking_token(
    monkeypatch: pytest.MonkeyPatch, summary_base64: str, region: str
) -> None:
    monkeypatch.setattr(cloud, "validate_file_url", public_url)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("users/me"):
            return httpx.Response(200, json={"objectId": "user", "nickname": "Player"})
        if request.url.path.endswith("gamesaves/"):
            return httpx.Response(301, headers={"Location": "/1.1/gamesaves"})
        if request.url.path.endswith("gamesaves"):
            assert json.loads(request.url.params["where"])["user"]["objectId"] == "user"
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "summary": summary_base64,
                            "modifiedAt": {"iso": "2025-01-01T00:00:00Z"},
                            "gameFile": {"url": "https://cdn.example.com/old.zip"},
                        },
                        {
                            "summary": summary_base64,
                            "modifiedAt": {"iso": "2026-01-01T00:00:00Z"},
                            "gameFile": {"url": "https://cdn.example.com/new.zip"},
                        },
                    ]
                },
            )
        assert request.url.path == "/new.zip"
        assert "X-LC-Session" not in request.headers
        return httpx.Response(200, content=archive_bytes())

    save = await CloudClient(transport=httpx.MockTransport(handler)).fetch(TOKEN, region)
    assert save.nickname == "Player"
    assert len(requests) == 3
    assert requests[1].url.path == "/1.1/gamesaves"
    assert requests[1].url.host == httpx.URL(cloud.REGIONS[region].base).host
    assert all(request.headers["X-LC-Session"] == TOKEN for request in requests[:2])


@pytest.mark.parametrize("status", [401, 403, 429, 500])
async def test_upstream_http_errors_are_safe(status: int) -> None:
    client = CloudClient(transport=httpx.MockTransport(lambda _: httpx.Response(status, text=TOKEN)))
    with pytest.raises(PhiError) as error:
        await client.fetch(TOKEN)
    assert TOKEN not in str(error.value)


async def test_download_urls_must_use_https_public_hosts() -> None:
    for url in (
        "http://example.com/file",
        "https://127.0.0.1/file",
        "https://user:pass@example.com/file",
        "file:///tmp/save",
    ):
        with pytest.raises(PhiError):
            await cloud.validate_file_url(url)


class StubCloud(CloudClient):
    def __init__(self, saves: list[Save]) -> None:
        super().__init__()
        self.saves = saves

    async def fetch(self, token: str, region: str = "cn") -> Save:
        return self.saves.pop(0)


async def test_encrypted_accounts_survive_restart_and_unbind(tmp_path: Path, save: Save) -> None:
    service = PhiService(Store(tmp_path), StubCloud([save]))
    await service.bind("bot:user1", TOKEN, "cn")
    raw = b"".join(p.read_bytes() for p in tmp_path.glob("*.bin"))
    assert TOKEN.encode() not in raw
    assert "测试玩家".encode() not in raw
    restarted = PhiService(Store(tmp_path), StubCloud([]))
    assert (await restarted.account("bot:user1")).current == save
    with pytest.raises(PhiError):
        await restarted.account("bot:user2")
    await restarted.unbind("bot:user1")
    assert not list(tmp_path.glob("*.bin"))


async def test_unchanged_update_does_not_destroy_history(tmp_path: Path, save: Save) -> None:
    new = save.model_copy(update={"updated_at": "2026-10-14T00:00:00Z"}, deep=True)
    service = PhiService(Store(tmp_path), StubCloud([save, new, new]))
    await service.bind("user", TOKEN, "cn")
    await service.update("user")
    await service.update("user")
    assert (await service.account("user")).previous == save


async def test_concurrent_daily_sign_is_credited_once(tmp_path: Path, save: Save) -> None:
    service = PhiService(Store(tmp_path), StubCloud([save]))
    await service.bind("user", TOKEN, "cn")
    results = await asyncio.gather(*(service.sign("user", date(2026, 10, 14), 10) for _ in range(10)))
    assert sum(signed for signed, _ in results) == 1
    assert (await service.account("user")).notes == 10
