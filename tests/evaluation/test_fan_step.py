"""Fan step test in the twin (scripts/experiments/fan_step_test.py; THESIS_CONCLUSION §2)."""

from datetime import UTC, datetime

import pytest

from canovatwin.evaluation.fan_step import run_step_test, step_response
from canovatwin.operating import (
    ExperimentVariation,
    GenerationMetadata,
    OperatingConditions,
    generate_experiment_case,
)
from canovatwin.telemetry import Scenario

START = datetime(2026, 1, 1, tzinfo=UTC)
HARSH = OperatingConditions(workload="batch", baseline_load_kw=7.5, ambient_c=39, fan_response_s=18)
STEP = {"command_step_pct": -30.0, "command_step_fraction": 0.75, "command_step_s": 60}


def metadata(scenario, seed=0, conditions=None):
    return GenerationMetadata(
        scenario=scenario, count=360, seed=seed, start=START, conditions=conditions or OperatingConditions()
    )


def test_a_zero_step_leaves_every_window_unchanged():
    for scenario in (Scenario.NORMAL, Scenario.FAN_LOSS, Scenario.FAN_MISMATCH):
        plain = generate_experiment_case(metadata(scenario), ExperimentVariation())
        zero = generate_experiment_case(
            metadata(scenario), ExperimentVariation(command_step_pct=0.0, command_step_fraction=0.5)
        )
        assert plain == zero


def test_the_step_overrides_the_command_only_during_its_span():
    plain = generate_experiment_case(metadata(Scenario.NORMAL), ExperimentVariation()).window.samples
    stepped = generate_experiment_case(metadata(Scenario.NORMAL), ExperimentVariation(**STEP)).window.samples
    assert plain[:270] == stepped[:270]
    assert stepped[270].fan_command_pct == pytest.approx(plain[270].fan_command_pct - 30)
    assert all(s.fan_command_pct >= 0 for s in stepped)


@pytest.mark.parametrize("conditions", [None, HARSH])
@pytest.mark.parametrize("seed", [0, 7])
def test_full_severity_faults_separate_under_both_rules(conditions, seed):
    for scenario, truth in ((Scenario.FAN_LOSS, "fan_loss"), (Scenario.FAN_MISMATCH, "fan_mismatch")):
        response = run_step_test(metadata(scenario, seed, conditions), ExperimentVariation(**STEP))
        assert response.verdict("follows") == truth
        assert response.verdict("proportional") == truth


@pytest.mark.parametrize("conditions", [None, HARSH])
def test_at_half_severity_only_the_proportional_rule_separates(conditions):
    # A half-stuck feedback still moves about half as much as the command, so the
    # "does it follow at all" reading calls it fan loss; the proportional reading does not.
    variation = ExperimentVariation(severity=0.5, **STEP)
    loss = run_step_test(metadata(Scenario.FAN_LOSS, 3, conditions), variation)
    mismatch = run_step_test(metadata(Scenario.FAN_MISMATCH, 3, conditions), variation)
    assert loss.verdict("follows") == "fan_loss" and mismatch.verdict("follows") == "fan_loss"
    assert loss.verdict("proportional") == "fan_loss"
    assert mismatch.verdict("proportional") == "fan_mismatch"


def test_a_step_that_moves_nothing_is_refused():
    samples = generate_experiment_case(metadata(Scenario.NORMAL), ExperimentVariation()).window.samples
    with pytest.raises(ValueError, match="did not change"):
        step_response(samples, 270, 60)
    with pytest.raises(ValueError, match="inside the window"):
        step_response(samples, 340, 60)
