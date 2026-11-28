"""Exercise Phi commands through a dedicated local GsCore WebSocket."""

import argparse
import asyncio
import base64
import json
import uuid
from io import BytesIO
from pathlib import Path

import websockets
from PIL import Image
from pydantic import BaseModel, Field, JsonValue

ROOT = Path(__file__).resolve().parents[1]


class Segment(BaseModel):
    type: str
    data: JsonValue = None


class Reply(BaseModel):
    content: list[Segment] = Field(default_factory=list)


class Check(BaseModel):
    command: str
    passed: bool
    response: str


async def check_commands(port: int) -> list[Check]:
    checks: list[Check] = []
    commands = [
        ("phi帮助", ()),
        ("phi song Credits", ("Credits", "Frums")),
        ("phi chart Credits AT", ("Credits", "AT")),
        ("phi ill Credits", ()),
        ("#phi rand 14-15 IN", ("随机选曲", "IN")),
        ("phi randclg 45", ("课题总等级 45",)),
        ("phi b30", ("尚未绑定",)),
        ("phi绑定 invalid", ("SessionToken",)),
        ("phi tipgame", ("提示猜曲",)),
        ("phi ans", ("答案",)),
    ]
    async with websockets.connect(
        f"ws://127.0.0.1:{port}/ws/PhiPluginLocalCheck", open_timeout=10, max_size=8 * 1024 * 1024
    ) as socket:
        for command, expected in commands:
            frame = {
                "bot_id": "PhiPluginLocalCheck",
                "bot_self_id": "local-test",
                "msg_id": uuid.uuid4().hex,
                "user_type": "direct",
                "user_id": "PhiPluginSmokeTest",
                "user_pm": 6,
                "sender": {"nickname": "Phi-Plugin Local Test"},
                "content": [{"type": "text", "data": command}],
            }
            await socket.send(json.dumps(frame, ensure_ascii=False).encode("utf-8"))
            raw = await asyncio.wait_for(socket.recv(), timeout=20)
            reply = Reply.model_validate_json(raw)
            text = "\n".join(
                segment.data for segment in reply.content if segment.type == "text" and isinstance(segment.data, str)
            )
            if command in ("phi帮助", "phi ill Credits"):
                passed = False
                for segment in reply.content:
                    if (
                        segment.type == "image"
                        and isinstance(segment.data, str)
                        and segment.data.startswith("base64://")
                    ):
                        png = base64.b64decode(segment.data.removeprefix("base64://"), validate=True)
                        with Image.open(BytesIO(png)) as image:
                            passed = image.format == "PNG"
                            if command == "phi帮助":
                                passed = passed and image.width == 1280 and image.height > 1500
                            text = f"PNG {'帮助图' if command == 'phi帮助' else '曲绘'} {image.width}×{image.height}"
                        filename = "Help-live.png" if command == "phi帮助" else "Credits-live.png"
                        (ROOT / "artifacts" / filename).write_bytes(png)
            else:
                passed = all(value in text for value in expected)
            checks.append(Check(command=command, passed=passed, response=text))
            print(f"{'PASS' if passed else 'FAIL'} {command}: {text[:100]}", flush=True)
    return checks


async def main(port: int) -> None:
    checks = await check_commands(port)
    output = ROOT / "artifacts" / "live-smoke.json"
    output.write_text(
        json.dumps([check.model_dump() for check in checks], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if not all(check.passed for check in checks):
        raise SystemExit("Some live commands failed; see artifacts/live-smoke.json")
    print(f"{len(checks)} live checks passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    asyncio.run(main(parser.parse_args().port))
