import base64
import struct
from io import BytesIO
from zipfile import ZipFile

import pytest
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from utils.catalog import Catalog
from utils.models import Chart, Record, Save, Song, Summary
from utils.parser import IV, KEY


def varint(value: int) -> bytes:
    return bytes((value,)) if value < 128 else bytes(((value & 127) | 128, value >> 7))


def string(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return varint(len(encoded)) + encoded


def encrypt(value: bytes, version: int = 1) -> bytes:
    padder = padding.PKCS7(128).padder()
    padded = padder.update(value) + padder.finalize()
    encryptor = Cipher(algorithms.AES(KEY), modes.CBC(IV)).encryptor()
    return bytes((version,)) + encryptor.update(padded) + encryptor.finalize()


def summary_bytes() -> bytes:
    return b"\x02" + struct.pack("<Hf", 345, 15.0) + varint(157) + string("avatar") + struct.pack("<12H", *range(12))


def archive_bytes(progress_version: int = 5, progress_tail: bytes = b"", progress_data: bytes | None = None) -> bytes:
    first = bytes((5, 4)) + struct.pack("<if", 987654, 98.5) + struct.pack("<if", 1000000, 100)
    second = bytes((8, 0)) + struct.pack("<if", 920000, 94.25)
    records = b"\x02" + string("测试.Song.0") + varint(len(first)) + first
    records += string("Credits.Frums.0") + varint(len(second)) + second
    user = b"\x01" + string("测试简介") + string("avatar") + string("background")
    progress = b"\x00" + string("completed") + varint(150) + b"\x01\x00" + b"\x01\x02\x03\x04\x05"
    if progress_data is not None:
        progress = progress_data
    buffer = BytesIO()
    with ZipFile(buffer, "w") as zipped:
        zipped.writestr("gameRecord", encrypt(records))
        zipped.writestr("user", encrypt(user))
        zipped.writestr("gameProgress", encrypt(progress + progress_tail, version=progress_version))
    return buffer.getvalue()


@pytest.fixture
def summary() -> Summary:
    return Summary(
        save_version=2,
        challenge=345,
        rks=15,
        game_version=157,
        avatar="avatar",
        cleared=[0] * 4,
        full_combo=[0] * 4,
        phi=[0] * 4,
    )


@pytest.fixture
def catalog() -> Catalog:
    songs = [
        Song(
            id=f"song{i}",
            name=f"歌曲 {i}",
            composer="Composer",
            illustrator="Artist",
            chapter="Chapter 1",
            bpm="180",
            charts=[Chart(song_id=f"song{i}", level="IN", constant=15 + i / 100)],
        )
        for i in range(40)
    ]
    songs[0].aliases = ["Zero", "别名"]
    return Catalog(songs)


@pytest.fixture
def save(summary: Summary) -> Save:
    return Save(
        nickname="测试玩家",
        updated_at="2026-10-13T15:00:00.000Z",
        summary=summary,
        records=[
            Record(
                song_id=f"song{i}", level="IN", score=1000000 if i < 3 else 980000, acc=100 if i < 3 else 98.5, fc=i < 3
            )
            for i in range(40)
        ],
    )


@pytest.fixture
def summary_base64() -> str:
    return base64.b64encode(summary_bytes()).decode()
