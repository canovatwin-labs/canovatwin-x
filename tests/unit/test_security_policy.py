"""SECURITY.md names the release series it covers and the limits the code enforces."""

from pathlib import Path

from canovatwin.api.boundary import LOCAL_HOSTS
from canovatwin.api.models import APPLICATION_VERSION
from canovatwin.api.settings import APISettings
from canovatwin.dataset_intake.upload import MAX_UPLOAD_BYTES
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
