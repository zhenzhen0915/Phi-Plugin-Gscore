"""Port of phi-plugin's binary readers and AES cloud-save decoder."""

import base64
import math
import struct
from io import BytesIO
from zipfile import BadZipFile, ZipFile

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .models import LEVELS, PhiError, Record, Save, Summary

KEY = base64.b64decode("6Jaa0qVAJZuXkZCLiOa/Ax5tIZVu+taKUN1V1nqwkks=")
IV = base64.b64decode("Kk/wisgNYwcAV8WVGMgyUw==")
MAX_ARCHIVE = 8 * 1024 * 1024


class Reader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.position = 0

    @property
    def remaining(self) -> int:
        return len(self.data) - self.position

    def take(self, length: int) -> bytes:
        if length < 0 or length > self.remaining:
            raise PhiError("云存档数据不完整，请重新同步游戏存档。")
        value = self.data[self.position : self.position + length]
        self.position += length
        return value

    def byte(self) -> int:
        return self.take(1)[0]

    def short(self) -> int:
        return int.from_bytes(self.take(2), "little")

    def integer(self) -> int:
        return int.from_bytes(self.take(4), "little", signed=True)

    def floating(self) -> float:
        value: float = struct.unpack("<f", self.take(4))[0]
        if not math.isfinite(value):
            raise PhiError("云存档包含无效数值。")
        return value

    def varint(self) -> int:
        first = self.byte()
        return (first & 0x7F) | (self.byte() << 7) if first & 0x80 else first

    def string(self) -> str:
        return self.take(self.varint()).decode("utf-8", errors="strict")


def parse_summary(data: str) -> Summary:
    reader = Reader(base64.b64decode(data, validate=True))
    version, challenge, rks = reader.byte(), reader.short(), reader.floating()
    game_version, avatar = reader.varint(), reader.string()
    counts = [(reader.short(), reader.short(), reader.short()) for _ in range(4)]
    return Summary(
        save_version=version,
        challenge=challenge,
        rks=rks,
        game_version=game_version,
        avatar=avatar,
        cleared=[c[0] for c in counts],
        full_combo=[c[1] for c in counts],
        phi=[c[2] for c in counts],
    )


def decrypt_entry(raw: bytes, name: str) -> bytes:
    supported = {"gameRecord": {1}, "user": {1}}
    if name not in (*supported, "gameProgress") or not raw:
        raise PhiError(f"{name} 存档数据缺失或无效。")
    # gameProgress 只读取稳定的前部字段，新增尾部字段无需限制版本号。
    if name in supported and raw[0] not in supported[name]:
        raise PhiError(f"{name} 存档版本 {raw[0]} 不受支持，请更新插件。")
    encrypted = raw[1:]
    if not encrypted or len(encrypted) % 16:
        raise PhiError("云存档加密数据损坏。")
    decryptor = Cipher(algorithms.AES(KEY), modes.CBC(IV)).decryptor()
    unpadder = padding.PKCS7(128).unpadder()
    plaintext = decryptor.update(encrypted) + decryptor.finalize()
    return unpadder.update(plaintext) + unpadder.finalize()


def parse_records(data: bytes) -> list[Record]:
    reader = Reader(data)
    song_count = reader.varint()
    records: list[Record] = []
    seen: set[str] = set()
    for _ in range(song_count):
        song_id = reader.string().removesuffix(".0")
        if song_id in seen:
            raise PhiError("云存档包含重复曲目记录。")
        seen.add(song_id)
        entry = Reader(reader.take(reader.varint()))
        mask, fc_mask = entry.byte(), entry.byte()
        if mask & ~0x1F:
            raise PhiError("云存档包含未知难度版本。")
        for i, level in enumerate(LEVELS):
            if mask & (1 << i):
                score, acc = entry.integer(), entry.floating()
                records.append(
                    Record(
                        song_id=song_id,
                        level=level,
                        score=score,
                        acc=acc,
                        fc=bool(fc_mask & (1 << i)) or score == 1_000_000,
                    )
                )
        if entry.remaining:
            raise PhiError("云存档成绩格式已变化，请更新插件。")
    if reader.remaining:
        raise PhiError("云存档成绩数量与内容不一致。")
    return records


def parse_progress(data: bytes) -> list[int]:
    progress = Reader(data)
    progress.byte()
    progress.string()
    progress.varint()
    progress.short()
    return [progress.varint() for _ in range(5)]


def parse_archive(archive: bytes, nickname: str, updated_at: str, summary: Summary) -> Save:
    if len(archive) > MAX_ARCHIVE:
        raise PhiError("云存档超过大小限制。")
    with ZipFile(BytesIO(archive)) as zipped:
        names = zipped.namelist()
        if "gameRecord" not in names:
            raise PhiError("云存档缺少 gameRecord。")
        if sum(f.file_size for f in zipped.infolist()) > MAX_ARCHIVE:
            raise PhiError("云存档解压后超过大小限制。")
        save = Save(
            nickname=nickname,
            updated_at=updated_at,
            summary=summary,
            records=parse_records(decrypt_entry(zipped.read("gameRecord"), "gameRecord")),
        )
        if "user" in names:
            user = Reader(decrypt_entry(zipped.read("user"), "user"))
            user.byte()
            save.intro, save.avatar, save.background = user.string(), user.string(), user.string()
        if "gameProgress" in names:
            save.money = parse_progress(decrypt_entry(zipped.read("gameProgress"), "gameProgress"))
    return save


INPUT_ERRORS = (ValueError, UnicodeError, BadZipFile)
