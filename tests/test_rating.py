import pytest
from utils.catalog import Catalog
from utils.models import Record, Save
from utils.rating import best30, chart_rks, rks_distribution, suggestions


def test_b30_uses_best27_and_phi3_independently(catalog: Catalog, save: Save) -> None:
    result = best30(save, catalog, 10)
    assert len(result.best) == 27
    assert len(result.phi) == 3
    assert len(result.overflow) == 10
    expected = (
        sum(
            sorted((chart_rks(r.acc, catalog.by_id[r.song_id].charts[0].constant) for r in save.records), reverse=True)[
                :27
            ]
        )
        + 45.03
    ) / 30
    assert result.rks == pytest.approx(expected)
    assert set(r.record.song_id for r in result.phi).issubset({r.record.song_id for r in result.best})


@pytest.mark.parametrize("acc,expected", [(69.99, 0), (70, 15 / 9), (100, 15)])
def test_rks_threshold_and_full_marks(acc: float, expected: float) -> None:
    assert chart_rks(acc, 15) == pytest.approx(expected)


def test_missing_slots_count_as_zero(catalog: Catalog, save: Save) -> None:
    save.records = save.records[:1]
    assert best30(save, catalog).rks == pytest.approx(1)


def test_histogram_uses_the_same_thirty_slots_as_rks(catalog: Catalog, save: Save) -> None:
    result = best30(save, catalog, 10)
    slots = rks_distribution(result)
    assert len(slots) == 30
    assert [slot.label for slot in slots[:3]] == ["P1", "P2", "P3"]
    assert [slot.label for slot in slots[3:]] == [f"B{i}" for i in range(1, 28)]
    assert sum(slot.value for slot in slots) / 30 == pytest.approx(result.rks)
    assert [slot.value for slot in slots[3:]] == [item.rks for item in result.best]
    assert all(slot.filled for slot in slots)


def test_histogram_keeps_zero_slots_and_duplicate_phi(catalog: Catalog, save: Save) -> None:
    save.records = save.records[:1]
    result = best30(save, catalog)
    slots = rks_distribution(result)
    assert sum(slot.filled for slot in slots) == 2
    assert slots[0].value == slots[3].value == 15
    assert sum(slot.value for slot in slots) / 30 == pytest.approx(result.rks)
    assert sum(slot.value == 0 for slot in slots) == 28


def test_unknown_chart_is_reported(catalog: Catalog, save: Save) -> None:
    save.records.append(Record(song_id="future", level="AT", score=1000000, acc=100, fc=True))
    assert best30(save, catalog).unknown == ["future [AT]"]


def test_every_suggestion_reaches_the_promised_gain(catalog: Catalog, save: Save) -> None:
    result = suggestions(save, catalog, 0.01, 100)
    assert result
    baseline = best30(save, catalog).rks
    for suggestion in result:
        replacement = Record(
            song_id=suggestion.song.id,
            level=suggestion.chart.level,
            score=1000000 if suggestion.target_acc == 100 else 999000,
            acc=suggestion.target_acc,
            fc=suggestion.target_acc == 100,
        )
        updated = save.model_copy(deep=True)
        updated.records = [
            r for r in updated.records if (r.song_id, r.level) != (replacement.song_id, replacement.level)
        ] + [replacement]
        assert best30(updated, catalog).rks - baseline >= 0.01 - 1e-9


def test_full_mark_phi_slot_can_be_the_only_path(catalog: Catalog, save: Save) -> None:
    save.records = [Record(song_id="song0", level="IN", score=999999, acc=99.99, fc=False)]
    result = suggestions(save, Catalog(catalog.songs[:1]), 0.4)
    assert len(result) == 1
    assert result[0].target_acc == 100
    assert result[0].gain > 0.4
