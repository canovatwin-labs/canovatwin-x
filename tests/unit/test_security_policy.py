"""SECURITY.md names the release series it covers and the limits the code enforces."""

from pathlib import Path

from canovatwin.api.boundary import LOCAL_HOSTS
from canovatwin.api.models import APPLICATION_VERSION, EARLIEST_START, LATEST_START
from canovatwin.api.settings import APISettings
from canovatwin.dataset_intake.upload import MAX_FUTURE_S, MAX_UPLOAD_BYTES
from canovatwin.dataset_intake.validator import MAX_ROWS
from canovatwin.persistence.sqlite import MAX_OFFSET

ROOT = Path(__file__).resolve().parents[2]
TEXT = (ROOT / "SECURITY.md").read_text()


def test_security_policy_names_the_current_release_series():
    major, minor, _ = APPLICATION_VERSION.split(".")
    assert f"{major}.{minor}.x araştırma prototipi" in TEXT


def test_security_policy_quotes_the_enforced_limits():
    assert APISettings.model_fields["max_request_bytes"].default == 2_000_000
    assert "en fazla 2 MB" in TEXT
    assert MAX_UPLOAD_BYTES == 1_000_000 and MAX_ROWS == 100_000
    assert "CSV en fazla 1 MB ve 100.000\n  satırdır" in TEXT
    assert f"`offset` 0–{MAX_OFFSET:,}".replace(",", ".") in TEXT
    assert all(f"`{host}`" in TEXT for host in LOCAL_HOSTS)


def test_security_policy_quotes_the_system_audit_limits():
    """System audit, findings 4, 5 and 8 (application 0.26.1)."""
    assert (EARLIEST_START.year, LATEST_START.year) == (2000, 2100)
    assert "`start` değeri 2000–2099 yılları (UTC) arasındadır" in TEXT
    assert MAX_FUTURE_S == 5 * 60 and "sunucu saatinden 5 dakikadan fazla ileride olan CSV" in TEXT
    assert "sentetik üniteye CSV\n  reddedilir" in TEXT


def test_security_policy_quotes_the_minor_audit_limits():
    """System audit, findings 9, 10 and 12 (application 0.27.0)."""
    from canovatwin.api.models import ScenarioBody, StreamBody
    from canovatwin.dataset_intake.upload import shown_file_name
    from canovatwin.policy import Policy

    flat = " ".join(TEXT.split())
    for body in (ScenarioBody, StreamBody):
        bounds = {type(m).__name__: m for m in body.model_fields["seed"].metadata}
        assert (bounds["Ge"].ge, bounds["Le"].le) == (-(2**53 - 1), 2**53 - 1)
    assert "`seed` ±(2^53 − 1) aralığındadır" in flat
    assert shown_file_name("x‮gpj.csv") == "xgpj.csv"
    assert "yön denetim karakterleri (U+202E gibi) atılır" in flat
    assert Policy().max_elapsed_s == 5.0
    assert "süre bütçesi duvar saatiyle 5 saniyedir" in flat and "`DEADLINE_EXCEEDED`" in flat
