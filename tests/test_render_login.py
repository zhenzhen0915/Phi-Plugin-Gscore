import json
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image
from utils.catalog import Catalog
from utils.commands import ALIASES, normalize_command
from utils.glass import rounded_mask
from utils.help_content import HELP_GROUPS
from utils.login import DeviceCode, PendingToken, TapLogin, TokenResponse
from utils.models import Save
from utils.rating import best30
from utils.render import Renderer, find_font


def test_glass_corner_uses_partial_pixel_coverage() -> None:
    corner = rounded_mask((64, 40), radius=14)
    assert corner.getpixel((0, 0)) == 0
    assert corner.getpixel((32, 20)) == 255
    assert any(corner.histogram()[1:255])


def test_b30_png_renders_chinese_and_all_slots(catalog: Catalog, save: Save, tmp_path: Path) -> None:
    if not any(
        p.is_file()
        for p in (Path("C:/Windows/Fonts/msyh.ttc"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    ):
        pytest.skip("No local test font")
    renderer = Renderer(str(find_font()))
    png = renderer.best30(save, best30(save, catalog))
    with Image.open(BytesIO(png)) as image:
        assert image.size == (1560, 2748)
        assert image.getpixel((50, 10)) != image.getpixel((50, 270))
    (tmp_path / "b30.png").write_bytes(png)


def test_b30_contains_song_covers_and_handles_sparse_scores(catalog: Catalog, save: Save, tmp_path: Path) -> None:
    covers = tmp_path / "illLow"
    covers.mkdir()
    Image.new("RGB", (240, 135), "#27f58e").save(covers / "song0.png")
    save.records = save.records[:1]
    renderer = Renderer(illustrations=tmp_path)
    with Image.open(BytesIO(renderer.best30(save, best30(save, catalog)))) as image:
        assert image.getpixel((150, 302)) == (39, 245, 142)
        assert image.getpixel((150, 491)) == (39, 245, 142)
        assert image.width == 1560
    save.records = []
    with Image.open(BytesIO(renderer.best30(save, best30(save, catalog)))) as image:
        assert image.height == 1375


def test_help_menu_covers_every_registered_command() -> None:
    documented = {normalize_command(item.command) for group in HELP_GROUPS for item in group.items}
    assert documented == set(ALIASES.values())


def test_taptap_pending_payload_is_not_an_access_token() -> None:
    result = TokenResponse.model_validate({"data": {"error": "authorization_pending", "error_description": "waiting"}})
    assert isinstance(result.data, PendingToken)


def test_qrcode_is_local_png() -> None:
    code = DeviceCode(device_code="code", expires_in=120, qrcode_url="https://www.taptap.cn/example", interval=5)
    with Image.open(BytesIO(TapLogin.qr_image(code))) as image:
        assert image.format == "PNG"
        assert image.width == image.height


async def test_taptap_pending_and_slow_down_respect_polling() -> None:
    code = DeviceCode(device_code="code", expires_in=120, qrcode_url="https://example.com", interval=5)
    login = TapLogin(httpx.MockTransport(lambda _: httpx.Response(400, json={"data": {"error": "slow_down"}})))
    assert await login.poll(code) is None
    assert code.interval == 10


async def test_taptap_profile_and_mac_algorithm_reach_leancloud() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/token"):
            return httpx.Response(
                200,
                json={
                    "data": {
                        "kid": "kid",
                        "access_token": "access",
                        "mac_key": "key",
                        "mac_algorithm": "hmac-sha-1",
                        "token_type": "mac",
                        "scope": "public_profile",
                    }
                },
            )
        if request.url.path.endswith("/profile/v1"):
            assert request.headers["Authorization"].startswith('MAC id="kid"')
            return httpx.Response(200, json={"data": {"openid": "open", "unionid": "union", "name": "Player"}})
        auth = json.loads(request.content)["authData"]["taptap"]
        assert auth["mac_algorithm"] == "hmac-sha-1"
        assert auth["openid"] == "open"
        return httpx.Response(200, json={"sessionToken": "a" * 25})

    code = DeviceCode(device_code="code", expires_in=120, qrcode_url="https://example.com", interval=5)
    assert await TapLogin(httpx.MockTransport(handle)).poll(code) == "a" * 25
    assert len(requests) == 3
