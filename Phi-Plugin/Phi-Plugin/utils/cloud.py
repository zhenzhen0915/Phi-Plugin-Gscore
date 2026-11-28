"""Read-only cloud-save access via the endpoints used by phi-plugin."""

import asyncio
import ipaddress
import json
import re
import socket
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from .models import CloudSaves, CloudUser, PhiError, Save
from .parser import INPUT_ERRORS, MAX_ARCHIVE, parse_archive, parse_summary


@dataclass(frozen=True)
class Region:
    base: str
    app_id: str
    app_key: str

    @property
    def headers(self) -> dict[str, str]:
        return {"X-LC-Id": self.app_id, "X-LC-Key": self.app_key, "User-Agent": "LeanCloud-CSharp-SDK/1.0.3"}


REGIONS = {
    "cn": Region(
        "https://rak3ffdi.cloud.tds1.tapapis.cn/1.1", "rAK3FfdieFob2Nn8Am", "Qr9AEqtuoSVS3zeD6iVbM4ZC0AtkJcQ89tywVyi0"
    ),
    "gb": Region(
        "https://kviehlel.cloud.ap-sg.tapapis.com/1.1", "kviehleldgxsagpozb", "tG9CTm0LDD736k9HMM9lBZrbeBGRmUkjSfNLDNib"
    ),
}


def validate_token(token: str) -> None:
    if re.fullmatch(r"[A-Za-z0-9]{25}", token) is None:
        raise PhiError("SessionToken 应为 25 位英文字母或数字，请在私聊中绑定。")


def check_status(response: httpx.Response) -> None:
    if response.status_code in (401, 403):
        raise PhiError("凭据已失效或没有访问权限，请重新绑定。")
    if response.status_code == 429:
        raise PhiError("上游请求过于频繁，请稍后再试。")
    if not response.is_success:
        raise PhiError(f"云存档服务暂不可用（HTTP {response.status_code}）。")


async def validate_file_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise PhiError("云存档下载地址无效。")
    try:
        addresses = await asyncio.to_thread(
            socket.getaddrinfo, parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM
        )
    except socket.gaierror as error:
        raise PhiError("无法解析云存档下载地址，请检查网络后重试。") from error
    if not addresses or any(not ipaddress.ip_address(address[4][0]).is_global for address in addresses):
        raise PhiError("云存档下载地址不是公开网络地址。")


class CloudClient:
    def __init__(self, timeout: float = 25, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.timeout = timeout
        self.transport = transport

    async def fetch(self, token: str, region: str = "cn") -> Save:
        validate_token(token)
        if region not in REGIONS:
            raise PhiError("服务器请选择 cn（国服）或 gb（国际服）。")
        endpoint = REGIONS[region]
        headers = endpoint.headers | {"X-LC-Session": token}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, transport=self.transport, follow_redirects=False
            ) as client:
                response = await client.get(f"{endpoint.base}/users/me", headers=headers)
                check_status(response)
                user = CloudUser.model_validate_json(response.content)
                where = json.dumps({"user": {"__type": "Pointer", "className": "_User", "objectId": user.objectId}})
                response = await client.get(
                    f"{endpoint.base}/gamesaves",
                    headers=headers,
                    params={"skip": "0", "limit": "100", "where": where, "include": "cover,gameFile"},
                )
                check_status(response)
                candidates = [
                    s for s in CloudSaves.model_validate_json(response.content).results if s.gameFile is not None
                ]
                if not candidates:
                    raise PhiError("没有找到云存档，请先在游戏内完成云同步。")
                latest = max(candidates, key=lambda s: datetime.fromisoformat(s.modifiedAt.iso.replace("Z", "+00:00")))
                summary = parse_summary(latest.summary)
                if summary.save_version <= 1:
                    raise PhiError("云存档版本过低，请更新游戏并重新同步。")
                game_file = latest.gameFile
                if game_file is None:
                    raise PhiError("云存档没有下载文件。")
                await validate_file_url(game_file.url)
                chunks: list[bytes] = []
                size = 0
                async with client.stream("GET", game_file.url) as stream:
                    check_status(stream)
                    async for chunk in stream.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_ARCHIVE:
                            raise PhiError("云存档超过大小限制。")
                        chunks.append(chunk)
                return await asyncio.to_thread(
                    parse_archive, b"".join(chunks), user.nickname, latest.modifiedAt.iso, summary
                )
        except httpx.RequestError as error:
            raise PhiError("无法连接云存档服务，请检查网络后重试。") from error
        except (*INPUT_ERRORS, ValidationError) as error:
            raise PhiError("云存档格式无法解析，请更新插件或重新同步存档。") from error
