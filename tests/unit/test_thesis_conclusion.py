"""docs/THESIS_CONCLUSION.md: the productisation section stays short and complete, and the
fan step numbers it quotes are the ones the twin produces today."""

import re
import runpy
from pathlib import Path

import pytest

from canovatwin.version import ENGINE_VERSION

ROOT = Path(__file__).resolve().parents[2]
TEXT = (ROOT / "docs/THESIS_CONCLUSION.md").read_text()


REVIEW = "3. Dış incelemenin diğer bulguları (motor 0.7.0–0.13.0)"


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
        "Yönetici özeti ve sağlık puanı",
        "Geri bildirimden doğruluk raporu",
    ):
        assert topic in titles
    # Buyer round 2 (C11-C17): the named protocols and tools are written down.
    for name in (
        "BACnet/IP, Modbus TCP veya OPC UA",
        "Microsoft Teams",
        "ServiceNow, Jira",
        "TimescaleDB",
        "Docker",
    ):
        assert name in body


def test_pilot_criteria_are_marked_as_the_buyers_unmeasured_proposal():
    body = section("8. Ürünleşme için gerekenler")
    pilot = body[body.index("**Pilot kabul ölçütleri.**") :]
    pilot = pilot[: pilot.index("\n8. ")]
    assert "Alıcı şu hedefleri önerdi; hiçbiri ölçülmedi" in pilot
    for target in (
        "%60",
        "haftada en fazla 1 yanlış alarm",
        "%70",
        "3 ay, 10 ünite, veri alıcının kendi BMS dışa aktarımından",
        "teknisyenden önce bildirilir",
    ):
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


def test_buyer_round_two_measurements_are_written_with_their_script():
    """The A1 and A2 tables are printed by review_conditions.py partial / fanband."""
    review = section(REVIEW)
    assert "| Normal | 0/20 / 0/20 | 20/20 / 13/20 |" in review
    assert "| Eksik sensör verisi | 0/20 / 0/20 | 0/20 / 0/20 |" in review
    assert "`scripts/experiments/review_conditions.py partial`" in review
    fan = section("2. Bilinen sınır: fan kaybı ve fan uyumsuzluğu (yaklaşık %81)")
    assert (
        "| Fan kaybı, zor koşul ve %80'de başlangıç | uyumsuzluk Yüksek 14, Orta 6 | uyumsuzluk Orta 20 |"
        in fan
    )
    assert "doğru fan uyumsuzluğu teşhisleri de (60/60)" in fan
    assert "`scripts/experiments/review_conditions.py fanband`" in fan
    lbnl = section("4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis")
    assert "44\narızalı günün 1'inde" in lbnl and "18 arızasız günün\n0'ında" in lbnl


def test_future_work_and_limits_carry_the_buyer_items():
    future = section("7. Sahaya geçmek ve gelecek çalışma")
    for item in (
        "Kod bu turdan sonra donduruldu (uygulama 0.25.1, motor 0.11.0)",
        "yalnız otomatik yeniden açma hatası düzeltildi (uygulama 0.25.2, motor değişmedi)",
        "Kanal sayısına göre kademeli teşhis",
        "pencere pencere taranması",
        "zaman\n   çizelgesinde",
        '"kapat ve geri bildirim ver"',
        '"Teknik" başlığı altında',
        "Ekipman eklemek ve analiz ayarlarını değiştirmek panelden yapılabilmeli",
    ):
        assert item in future, item
    limits = section("6. Modelin ve kapsamın sınırları")
    for item in (
        "Yalnız simülasyonla eğitildi",
        "11 kanalın 3–5'i var ve 10 sınıftan yalnız 2'si",
        "Fan kaybı ile fan uyumsuzluğu karışabilir",
        'güveni en fazla "Orta" gösterir',
        "0,5 °C sensör sapması yakalanmaz, 1 °C yakalanır",
        "Donma kontrolü yalnız iki sıcaklık sensöründe",
        "Olasılıklar kalibre edilmedi",
        "Güven bantları sabit eşiklerden gelir",
        "yalnız son\n   3–600 satır incelenir",
        "Eksik kanalda küçük arıza kaçar",
    ):
        assert item in limits, item


def test_buyer_round_three_is_written_with_its_measurements():
    """The B6 table is printed by review_conditions.py severity; the C items are named."""
    review = section(REVIEW)
    for row in (
        "| 1,0 | 20/20 | 20/20 |",
        "| 0,5 | 15/20 | 20/20 |",
        "| 0,4 | 0/20 | 20/20 |",
        "| 0,3 | 0/20 | 20/20 |",
    ):
        assert row in review, row
    assert "`scripts/experiments/review_conditions.py severity`" in review
    assert "haberleşme kaybı ve kontrol salınımı 20/20" in review
    product = section("8. Ürünleşme için gerekenler")
    for item in (
        "haftalık rapor",
        "3 ayda 40\n    uyarı, 28'i doğru",
        "paylaşılan anahtar kalkar",
        '"veri gelmiyor"',
    ):
        assert item in product, item


def test_final_buyer_review_decision_and_items_are_written():
    """The partial-coverage trade-off is a written decision, with the alternative kept as work."""
    limits = section("6. Modelin ve kapsamın sınırları")
    assert "44 arızalı günün 35'i aynı sonucu aldı" in limits
    assert '"Belirti yok" arıza yok demek\n   değildir.' in limits
    assert "seçenek a" in limits
    assert "zor koşulda 20 fan kaybının 16'sı, geç başlayan arızada 20'sinin 20'si" in limits
    future = section("7. Sahaya geçmek ve gelecek çalışma")
    assert "Kısmi kapsamda kör nokta sayacı" in future
    assert 'adaysız "inceleme\n   gerekli" sayısının azaltılması' in future
    product = section("8. Ürünleşme için gerekenler")
    assert "kısmi kapsamda kaçırılan arıza sayısı ayrıca raporlanır" in product


def test_system_audit_reopen_fix_is_written_with_its_measurement():
    """The 20/20 counts are asserted by tests/integration/test_review_queue.py."""
    review = section(REVIEW)
    assert '20 tohumun 20\'sinde ilk analiz 1 °C çözünürlükle "belirti yok" verdi' in review
    assert "aynı deneyde 20/20 olay açıldı ve kuyruğa girdi" in review
    assert "`tests/integration/test_review_queue.py`" in review
    assert "Kişinin kapattığı olay kapalı kalır." in review


def test_system_audit_calm_conditions_are_written_with_their_measurement():
    """The table is printed by review_conditions.py calm; the thresholds are the policy's."""
    from canovatwin.policy import Policy

    review = section(REVIEW)
    policy = Policy()
    assert (policy.low_inlet_c, policy.min_air_delta_c) == (5.0, 1.0)
    assert (policy.min_clear_span_s, policy.min_clear_samples) == (60.0, 30)
    assert (policy.max_unchanged_s, policy.unchanged_companion_c) == (60.0, 0.25)
    assert "Her kaynakta pencere en az 60 s ve 30 örnek olmalı" in review
    assert "giriş 5 °C'nin altına inmemeli" in review
    assert "ortalama 1 °C'nin\n  altında kalmamalı" in review
    for row in (
        "| Değiştirilmemiş | 20/20 | 20/20 | belirti yok |",
        "| Giriş 30. örnekten sonra donmuş | 20/20 | 0/20 | veri yetersiz (donmuş sensör) |",
        "| Giriş 28 °C düşük (yaklaşık −5 °C) | 20/20 | 0/20 | inceleme gerekli (düşük sıcaklık) |",
        "| Besleme = dönüş | 20/20 | 0/20 | inceleme gerekli (fark yok) |",
        "| İlk 3 satır | 20/20 | 0/20 | veri yetersiz (pencere kısa) |",
        "| İlk 30 satır (29 s) | 20/20 | 0/20 | veri yetersiz (pencere kısa) |",
        "| İlk 61 satır (60 s) | 20/20 | 20/20 | belirti yok |",
    ):
        assert row in review, row
    assert "`scripts/experiments/review_conditions.py calm`" in review
    assert "BT yükü sabit 0 kW olan dosya" in review
    lbnl = section("4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis")
    assert "Motor 0.12.0\nile aynı 62 gün yeniden çalıştırıldı" in lbnl


def test_system_audit_text_findings_are_corrected():
    """Findings 6, 13 and 14: alarm claim with its numbers, what the roles are, calibration."""

    def flat(text: str) -> str:
        return " ".join(text.split())

    claims = flat(section("5. Savunulabilir ve savunulamaz iddialar"))
    assert "Akış, sentetik ikizde alarmı kaçırmaz." not in claims
    assert "20 arızanın 20'sinde" in claims and "3.546 pencerenin 3.512'sinde (%99,0)" in claims
    assert "0,5 °C sensör sapması 0/20" in claims
    assert '"Akış sentetik ikizde hiçbir arızayı kaçırmaz."' in claims
    intro = flat(TEXT[: TEXT.index("## 1.")])
    for item in ("deterministik", "tek bir öğrenilmiş sınıflandırıcı", "Dil modeli çağrısı yoktur"):
        assert item in intro, item
    assert "22 vakalık değerlendirmede eleştirmen hiçbir adayı çıkarmadı" in intro
    assert "ECE" in claims and "0,005" in claims
    limits = flat(section("6. Modelin ve kapsamın sınırları"))
    assert "sentetik test kümesinde kalibrasyon hatası (ECE) 0,005" in limits
    assert "ECE" in section("8. Ürünleşme için gerekenler")


def test_system_audit_minor_findings_are_written_with_their_measurement():
    """Findings 9-12. The long-window table is printed by review_conditions.py long; the
    time budget was measured on 66 analyses of 600 samples (no code change)."""
    from canovatwin.policy import Policy

    def flat(text: str) -> str:
        return " ".join(text.split())

    assert Policy().max_clear_span_s == 12 * 3600 and Policy().max_elapsed_s == 5.0
    review = section(REVIEW)
    assert "**Sakin sonucun üst sınırı (motor 0.13.0, sistem denetimi bulgu 11).**" in review
    for row in (
        "| Saatte bir satır (25 gün), değiştirilmemiş | 20/20 | 0/20 | veri yetersiz (pencere uzun) |",
        "| Saatte bir satır, son 24 satırda giriş +3 °C (1 gün) | 20/20 | 0/20 | veri yetersiz (pencere uzun) |",
        "| Saatte bir satır, son 200 satırda giriş +3 °C (8 gün) | 0/20 | 0/20 | inceleme gerekli (artış) |",
        "| Dakikada bir satır (10 saat) | 20/20 | 20/20 | belirti yok |",
        "| Dakikada bir satır, son 60 satırda giriş +3 °C (1 saat) | 20/20 | 20/20 | belirti yok (artış bulunmadı) |",
        "| 73 saniyede bir satır (12,1 saat) | 20/20 | 0/20 | veri yetersiz (pencere uzun) |",
    ):
        assert row in review, row
    assert "`scripts/experiments/review_conditions.py long`" in review
    assert "`tests/integration/test_engine_0130_rules.py`" in review
    assert "artışı bulmaz" in flat(review)
    limits = flat(section("6. Modelin ve kapsamın sınırları"))
    assert "en az 60 s ve 30 satır, en fazla 12 saatse" in limits
    assert "son saatindeki 3 °C artış 20 pencerenin 20'sinde kaçtı" in limits
    future = flat(section("7. Sahaya geçmek ve gelecek çalışma"))
    assert "Denetimin kalan küçük bulguları (9–12) açık kalır." not in future
    assert "uygulama 0.27.0, motor 0.13.0" in future
    assert "2^53 − 1" in future and "yön denetim karakterleri" in future
    assert "en yavaşı 25,9 ms" in future and "kod değiştirilmedi" in future
    lbnl = flat(section("4. Gerçek bina verisi: 44 arızalı günün 0'ında teşhis"))
    assert "Motor 0.13.0 ile de aynı 62 gün yeniden çalıştırıldı" in lbnl
