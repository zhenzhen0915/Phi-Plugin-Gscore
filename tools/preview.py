"""Generate a B30 preview with explicitly synthetic scores."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Phi-Plugin" / "Phi-Plugin"))


def main() -> None:
    from utils.catalog import Catalog
    from utils.models import Record, Save, Summary
    from utils.rating import best30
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
    output.write_bytes(Renderer().best30(save, result))
    print(output)
    help_output = ROOT / "artifacts" / "Help-preview.png"
    help_output.write_bytes(Renderer().help())
    print(help_output)


if __name__ == "__main__":
    main()
