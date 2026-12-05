"""docs/THESIS_CONCLUSION.md: the productisation section stays short and complete, and the
fan step numbers it quotes are the ones the twin produces today."""

import re
import runpy
from pathlib import Path

import pytest

from canovatwin.version import ENGINE_VERSION

ROOT = Path(__file__).resolve().parents[2]
TEXT = (ROOT / "docs/THESIS_CONCLUSION.md").read_text()


def section(title: str) -> str:
    start = TEXT.index(f"## {title}")
    end = TEXT.find("\n## ", start + 1)
    return TEXT[start : end if end != -1 else None]


def test_header_names_the_current_engine():
    assert f"Motor {ENGINE_VERSION} ·" in TEXT.splitlines()[2]


def test_productisation_section_has_at_most_ten_items_covering_the_buyer_topics():
    body = section("8. Ürünleşme için gerekenler")
    items = re.findall(r"^(\d+)\. \*\*(.+?)\*\*", body, flags=re.MULTILINE)
    assert 1 <= len(items) <= 10
    assert [int(number) for number, _ in items] == list(range(1, len(items) + 1))
    titles = " | ".join(title for _, title in items)
    for topic in (
        "Canlı BMS bağlantısı",
        "Kurumsal giriş ve roller",
        "Bildirim",
        "Çoklu ünite ve veritabanı",
        "Pilot kabul ölçütleri",
        "Kalibrasyon",
    ):
        assert topic in titles


def test_pilot_criteria_are_marked_as_the_buyers_unmeasured_proposal():
    body = section("8. Ürünleşme için gerekenler")
    pilot = body[body.index("**Pilot kabul ölçütleri.**") :]
    pilot = pilot[: pilot.index("\n8. ")]
    assert "Alıcı şu hedefleri önerdi; hiçbiri ölçülmedi" in pilot
    for target in ("%60", "haftada en fazla 1 yanlış alarm", "%70", "3 ay"):
        assert target in pilot


@pytest.fixture(scope="module")
def fan_step():
    return runpy.run_path(str(ROOT / "scripts/experiments/fan_step_test.py"), run_name="fan_step")


def test_fan_step_table_matches_the_twin(fan_step):
    labels = {"varsayılan": "Varsayılan", "zor": "Zor"}
    proportional_total = 0
    for label, conditions in fan_step["CONDITIONS"]:
        for severity, quoted in ((1.0, "1,0"), (0.5, "0,5")):
            results = list(fan_step["responses"](conditions, severity))
            follows = sum(r.verdict("follows") == truth for truth, r in results)
            proportional = sum(r.verdict("proportional") == truth for truth, r in results)
            mismatch = sum(r.verdict("follows") == truth for truth, r in results if truth == "fan_mismatch")
            proportional_total += proportional
            follows_cell = f"{follows}/40" + ("" if follows == 40 else f" (uyumsuzluk {mismatch}/20)")
            row = f"| {labels[label]} | {quoted} | {follows_cell} | {proportional}/40 |"
            assert row in TEXT, row
    assert f"Fan adım testi ikizde {proportional_total}/160 ayırdı" in TEXT
    assert "Bu kontrolün ayırma\nbaşarısı ölçülmedi" not in TEXT


def test_lbnl_coverage_and_mixed_resolution_results_are_written_down():
    assert "| RTU | 21 | 3/11 / 4/11 | F03, F08 |" in section(
        "4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis"
    )
    assert "| Ekipman ayarında bildirilen 1 °C (motor 0.9.0) | 0 | 0 / 0 |" in TEXT
    assert "`scripts/experiments/review_conditions.py mixed`" in TEXT
