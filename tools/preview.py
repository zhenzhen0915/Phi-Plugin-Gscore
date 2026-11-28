"""Generate a B30 preview with explicitly synthetic scores."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Phi-Plugin" / "Phi-Plugin"))


def main(avatar_path: Path | None = None) -> None:
    from utils.avatars import read_avatar
    from utils.catalog import Catalog
    from utils.models import Record, Save, Summary
    from utils.profile import chart_profile, load_votes
    from utils.rating import best30, rate_records
    from utils.render import Renderer

    catalog = Catalog.load()
    charts = sorted((c for song in catalog.songs for c in song.charts), key=lambda c: c.constant, reverse=True)[:40]
    records = [
        Record(
            song_id=c.song_id,
            level=c.level,
            score=1000000 if i < 3 else 995000 - i * 350,
            acc=100 if i < 3 else 99.8 - i * 0.08,
            fc=i < 3,
        )
        for i, c in enumerate(charts)
    ]
    summary = Summary(
        save_version=2,
        challenge=345,
        rks=0,
        game_version=157,
        avatar="",
        cleared=[0] * 4,
        full_combo=[0] * 4,
        phi=[0] * 4,
    )
    save = Save(nickname="Phi-Plugin · 演示数据", updated_at="2026-10-13T16:00:00Z", summary=summary, records=records)
    save.money = [745, 856, 4, 0, 0]
    for index, level in enumerate(("EZ", "HD", "IN", "AT")):
        summary.cleared[index] = sum(record.level == level for record in records)
        summary.full_combo[index] = sum(record.level == level and record.fc for record in records)
        summary.phi[index] = sum(record.level == level and record.acc == 100 for record in records)
    result = best30(save, catalog, overflow=6)
    save.summary.rks = result.rks
    output = ROOT / "artifacts" / "B30-preview.png"
    output.parent.mkdir(exist_ok=True)
    renderer = Renderer()
    profile = chart_profile(rate_records(save.records, catalog)[0], load_votes())
    avatar = read_avatar(avatar_path) if avatar_path is not None else None
    output.write_bytes(renderer.best30(save, result, profile=profile, avatar=avatar))
    print(output)
    profile_output = output.with_name("Chart-Profile-preview.png")
    profile_output.write_bytes(renderer.profile(save, profile))
    print(profile_output)
    help_output = ROOT / "artifacts" / "Help-preview.png"
    help_output.write_bytes(renderer.help())
    print(help_output)


if __name__ == "__main__":
    main()
