"""TapTap device-code login, kept in memory until the user approves it."""

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from io import BytesIO
from urllib.parse import urlsplit

import httpx
import qrcode
from pydantic import BaseModel, Field, ValidationError

from .cloud import REGIONS, check_status
from .models import PhiError


class DeviceCode(BaseModel):
    device_code: str
    expires_in: int = Field(gt=0, le=1800)
    qrcode_url: str
    interval: int = Field(default=5, ge=1, le=60)


class CodeResponse(BaseModel):
    data: DeviceCode


class AccessToken(BaseModel):
    kid: str
    access_token: str
    mac_key: str
    token_type: str
    mac_algorithm: str
    scope: str


class PendingToken(BaseModel):
    error: str


class TokenResponse(BaseModel):
    data: AccessToken | PendingToken | None = None
    error: str = ""


class Profile(BaseModel):
    openid: str
    unionid: str
    name: str = ""


class ProfileResponse(BaseModel):
    data: Profile


class LoginResponse(BaseModel):
    sessionToken: str


class TapLogin:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.device_id = uuid.uuid4().hex
        self.transport = transport

    async def start(self) -> DeviceCode:
        try:
            async with httpx.AsyncClient(timeout=25, transport=self.transport) as client:
                response = await client.post(
                    "https://accounts.tapapis.cn/oauth2/v1/device/code",
                    data={
                        "client_id": REGIONS["cn"].app_id,
                        "response_type": "device_code",
                        "scope": "public_profile",
                        "version": "2.1",
                        "platform": "unity",
                        "info": json.dumps({"device_id": self.device_id}),
                    },
                )
                check_status(response)
                return CodeResponse.model_validate_json(response.content).data
        except (httpx.RequestError, ValidationError) as error:
            raise PhiError("无法创建 TapTap 登录二维码，请稍后重试或使用 SessionToken 绑定。") from error

    @staticmethod
    def qr_image(code: DeviceCode) -> bytes:
        qr = qrcode.QRCode(box_size=10, border=4)
        qr.add_data(code.qrcode_url)
        qr.make(fit=True)
        with BytesIO() as buffer:
            qr.make_image(fill_color="black", back_color="white").save(buffer)
            return buffer.getvalue()

    async def poll(self, code: DeviceCode) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=25, transport=self.transport) as client:
                response = await client.post(
                    "https://accounts.tapapis.cn/oauth2/v1/token",
                    data={
                        "grant_type": "device_token",
                        "client_id": REGIONS["cn"].app_id,
                        "secret_type": "hmac-sha-1",
                        "code": code.device_code,
                        "version": "1.0",
                        "platform": "unity",
                        "info": json.dumps({"device_id": self.device_id}),
                    },
                )
                result = TokenResponse.model_validate_json(response.content)
                error_code = result.data.error if isinstance(result.data, PendingToken) else result.error
                if error_code in ("authorization_pending", "slow_down", "authorization_waiting"):
                    if error_code == "slow_down":
                        code.interval = min(code.interval + 5, 60)
                    return None
                check_status(response)
                if not isinstance(result.data, AccessToken):
                    raise PhiError("TapTap 授权未成功或二维码已失效，请重新登录。")
                token = result.data
                url = f"https://open.tapapis.cn/account/profile/v1?client_id={REGIONS['cn'].app_id}"
                parsed = urlsplit(url)
                timestamp, nonce = str(int(time.time())), secrets.token_urlsafe(16)
                canonical = f"{timestamp}\n{nonce}\nGET\n{parsed.path}?{parsed.query}\n{parsed.hostname}\n443\n\n"
                mac = base64.b64encode(
                    hmac.new(token.mac_key.encode(), canonical.encode(), hashlib.sha1).digest()
                ).decode()
                auth = f'MAC id="{token.kid}", ts="{timestamp}", nonce="{nonce}", mac="{mac}"'
                response = await client.get(url, headers={"Authorization": auth})
                check_status(response)
                profile = ProfileResponse.model_validate_json(response.content).data
                response = await client.post(
                    f"{REGIONS['cn'].base}/users",
                    headers=REGIONS["cn"].headers,
                    json={"authData": {"taptap": {**token.model_dump(), **profile.model_dump()}}},
                )
                check_status(response)
                return LoginResponse.model_validate_json(response.content).sessionToken
        except (httpx.RequestError, ValidationError) as error:
            raise PhiError("TapTap 登录响应异常，请稍后重试。") from error
