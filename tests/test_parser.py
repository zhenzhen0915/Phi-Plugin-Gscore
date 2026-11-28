import struct
from io import BytesIO
from zipfile import ZipFile

import pytest
from conftest import archive_bytes, encrypt, string, varint
from utils.models import PhiError, Summary
from utils.parser import Reader, decrypt_entry, parse_archive, parse_records, parse_summary


def test_archive_decodes_unicode_sparse_difficulties_fc_and_profile(summary: Summary) -> None:
    save = parse_archive(archive_bytes(), "Player", "2026-10-13T15:00:00Z", summary)
    assert [(r.song_id, r.level, r.score, r.acc, r.fc) for r in save.records] == [
        ("测试.Song", "EZ", 987654, 98.5, False),
        ("测试.Song", "IN", 1000000, 100, True),
        ("Credits.Frums", "AT", 920000, 94.25, False),
    ]
    assert (save.intro, save.avatar, save.background, save.money) == (
        "测试简介",
        "avatar",
        "background",
        [1, 2, 3, 4, 5],
    )


def test_summary_counts_are_interleaved(summary_base64: str) -> None:
    summary = parse_summary(summary_base64)
    assert summary.rks == 15
    assert summary.game_version == 157
    assert summary.cleared == [0, 3, 6, 9]
    assert summary.full_combo == [1, 4, 7, 10]
    assert summary.phi == [2, 5, 8, 11]


def test_varint_and_utf8_multibyte_string() -> None:
    reader = Reader(varint(300) + string("测试" * 30))
    assert reader.varint() == 300
    assert reader.string() == "测试" * 30
    assert reader.remaining == 0


@pytest.mark.parametrize("payload", [b"", b"\x01\x80", b"\x01\x03abc\x0a\x04"])
def test_truncated_records_are_rejected(payload: bytes) -> None:
    with pytest.raises(PhiError):
        parse_records(payload)


def test_future_entry_version_is_rejected() -> None:
    with pytest.raises(PhiError, match="版本"):
        decrypt_entry(encrypt(b"anything", version=2), "gameRecord")


@pytest.mark.parametrize("version", [0, 1, 2, 3, 4, 5, 6, 255])
def test_progress_version_and_extra_fields_do_not_block_scores(version: int, summary: Summary) -> None:
    archive = archive_bytes(progress_version=version, progress_tail=b"\x01\x02\x08new-fields")
    save = parse_archive(archive, "Player", "2026-10-14T00:00:00Z", summary)
    assert save.money == [1, 2, 3, 4, 5]
    assert len(save.records) == 3
    assert save.records[1].acc == 100
    assert save.intro == "测试简介"


@pytest.mark.parametrize("data", [b"", b"\x00\x80", b"\x00" + string("completed") + varint(150) + b"\x01\x00\x01"])
def test_new_progress_version_still_rejects_truncated_data(data: bytes, summary: Summary) -> None:
    with pytest.raises(PhiError, match="不完整"):
        parse_archive(archive_bytes(progress_version=5, progress_data=data), "Player", "date", summary)


def test_progress_multibyte_data_units_are_preserved(summary: Summary) -> None:
    data = b"\x0f" + string("\u6d4b\u8bd5") + varint(300) + struct.pack("<H", 551)
    data += b"".join(varint(value) for value in (1023, 999, 128, 0, 3))
    save = parse_archive(archive_bytes(progress_version=5, progress_data=data), "Player", "date", summary)
    assert save.money == [1023, 999, 128, 0, 3]


@pytest.mark.parametrize("raw", [b"", b"\x05", b"\x05not-a-complete-block"])
def test_progress_empty_or_broken_encryption_is_rejected(raw: bytes) -> None:
    with pytest.raises(PhiError):
        decrypt_entry(raw, "gameProgress")


def test_nonfinite_and_out_of_range_values_are_rejected() -> None:
    payload = b"\x01" + string("song") + b"\x0a\x01\x00" + struct.pack("<if", 123, float("nan"))
    with pytest.raises(PhiError):
        parse_records(payload)
    with pytest.raises(ValueError):
        parse_records(payload[:-4] + struct.pack("<f", 101))


def test_missing_record_archive_is_rejected(summary: Summary) -> None:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as zipped:
        zipped.writestr("user", b"anything")
    with pytest.raises(PhiError, match="gameRecord"):
        parse_archive(buffer.getvalue(), "Player", "date", summary)
