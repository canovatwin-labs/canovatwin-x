"""README states the limits the code and the measurements show (system audit, finding 7)."""

from pathlib import Path

from canovatwin.coverage import CHANNELS
from canovatwin.policy import Policy

# Line breaks fall anywhere in wrapped Markdown; compare words with single spaces.
TEXT = " ".join((Path(__file__).resolve().parents[2] / "README.md").read_text().split())
LIMITS = TEXT[TEXT.index("## Limits") : TEXT.index("Development and quality gate")]


def test_partial_coverage_behaviour_is_current():
    assert len(CHANNELS) == 11
    assert "without all 11 channels only data quality is diagnosed" not in LIMITS
    assert "reported as needing review without a cause" in LIMITS
    assert '"no signs on measured channels (partial coverage)"' in LIMITS
    policy = Policy()
    assert (policy.min_clear_span_s, policy.min_clear_samples) == (60.0, 30)
    assert "at least 60 s and 30 rows" in LIMITS


def test_the_main_partial_coverage_risk_is_stated_with_its_numbers():
    assert "35 of 44 faulty days" in LIMITS
    assert "severity 0.4 and below" in LIMITS
    assert "not evidence of health" in LIMITS


def test_roles_are_described_as_deterministic_and_the_critic_as_inert_on_the_evaluation():
    assert "no language model" in TEXT
    assert "did not drop or reorder a candidate in any of the 22 evaluation cases" in TEXT


def test_calibration_is_stated_with_the_synthetic_measurement():
    assert "expected calibration error is 0.005" in LIMITS
