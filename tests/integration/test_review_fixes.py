"""Regression tests for the external review: clocks, model error, checks and onset."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from canovatwin.analysis.checks import CHECKS, FAN_PAIR_TEST, MAX_CHECKS, next_checks
from canovatwin.analysis.onset import ONSET_METRIC, STRENGTH_METRIC
from canovatwin.contracts import AnalysisRequest, FaultCode, Hypothesis, ResearchInputs
from canovatwin.evaluation.models import ExperimentManifest
from canovatwin.evaluation.runner import TWIN_VERSIONS, evaluate
from canovatwin.knowledge import demo_documents
from canovatwin.learning.dataset import DatasetSpec, SplitSeeds, generate_window, uses_reference
from canovatwin.operating import (
    ExperimentVariation,
    GenerationMetadata,
    OperatingConditions,
    generate_experiment_case,
    generate_operating_case,
)
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case, start_observed_at

START = datetime(2026, 12, 1, tzinfo=UTC)


def dynamic(scenario, *, seed=42, count=360, version="dynamic-1.1"):
    return generate_operating_case(
        GenerationMetadata(
            scenario=scenario,
            count=count,
            seed=seed,
            start=START,
            conditions=OperatingConditions(),
            generator_version=version,
        )
    )


def research_run(case):
    return Supervisor().run(
        AnalysisRequest(
            window=case.window,
            as_of=case.observation_time,
            research=ResearchInputs(documents=demo_documents()),
        )
    )


# --- generated windows end at "now" ------------------------------------------------------


@pytest.mark.parametrize("scenario", [Scenario.NORMAL, Scenario.COMMUNICATION_LOSS])
def test_default_windows_end_when_they_are_generated(scenario):
    before = datetime.now(UTC)
    case = generate_case(scenario, count=30)
    after = datetime.now(UTC)
    assert before <= case.observation_time <= after
    assert case.window.samples[-1].timestamp <= after


def test_start_observed_at_inverts_the_generation_lead():
    observed = datetime(2026, 12, 3, 23, 1, tzinfo=UTC)
    start = start_observed_at(observed, lambda probe: probe + timedelta(seconds=359))
    assert start == observed - timedelta(seconds=359)


# --- model error is measured against a plant the model does not know ---------------------


def test_model_error_is_not_zero_on_the_realistic_twin():
    research = research_run(dynamic(Scenario.COOLING_LOSS)).report.research
    assert research.model_mae_c > 0.02
    assert research.model_persistence_rmse_c > research.model_rmse_c


def test_dynamic_v10_records_keep_their_self_consistent_error():
    research = research_run(dynamic(Scenario.COOLING_LOSS, version="dynamic-1.0")).report.research
    assert research.model_mae_c == pytest.approx(0.0, abs=1e-9)


def test_persistence_error_is_published_as_verified_evidence():
    run = research_run(dynamic(Scenario.LOAD_SURGE))
    metrics = {e.metric: e for e in run.evidence if e.producer == "D06"}
    assert metrics["persistence_rmse_c"].value == pytest.approx(run.report.research.model_persistence_rmse_c)
    assert run.status == "completed"


# --- what to check next -------------------------------------------------------------------


def hypothesis(code):
    return Hypothesis(fault_code=code, explanation="x", supporting_evidence=("EV-1",))


def test_fan_pair_puts_the_discriminating_test_first():
    checks = next_checks((hypothesis(FaultCode.FAN_MISMATCH), hypothesis(FaultCode.FAN_LOSS)))
    assert checks[0] == FAN_PAIR_TEST
    assert checks[1:] == (CHECKS[FaultCode.FAN_MISMATCH], CHECKS[FaultCode.FAN_LOSS])


def test_checks_follow_candidate_order_and_are_capped():
    codes = (
        FaultCode.COOLING_LOSS,
        FaultCode.LOAD_SURGE,
        FaultCode.SENSOR_BIAS,
        FaultCode.AIRFLOW_RESTRICTION,
        FaultCode.CONTROL_OSCILLATION,
    )
    checks = next_checks(tuple(hypothesis(code) for code in codes))
    assert len(checks) == MAX_CHECKS
    assert checks[0] == CHECKS[FaultCode.COOLING_LOSS]
    assert next_checks(()) == ()
    assert set(CHECKS) == set(FaultCode)


def test_reports_carry_next_checks():
    clear = Supervisor().run(
        AnalysisRequest(window=dynamic(Scenario.NORMAL).window, as_of=START + timedelta(seconds=359))
    )
    assert clear.report.status == "clear" and clear.report.next_checks == ()
    fault = research_run(dynamic(Scenario.AIRFLOW_RESTRICTION))
    assert fault.report.next_checks[0] == CHECKS[FaultCode.AIRFLOW_RESTRICTION]


# --- estimated onset ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "scenario",
    [
        Scenario.FAN_LOSS,
        Scenario.FAN_MISMATCH,
        Scenario.SENSOR_BIAS,
        Scenario.LOAD_SURGE,
        Scenario.COOLING_LOSS,
        Scenario.AIRFLOW_RESTRICTION,
        Scenario.CONTROL_OSCILLATION,
        Scenario.COMBINED,
    ],
)
def test_onset_is_estimated_near_the_injected_change(scenario):
    for seed, fraction in ((3, 0.25), (4, 0.6)):
        metadata = GenerationMetadata(
            scenario=scenario, count=300, seed=seed, start=START, conditions=OperatingConditions()
        )
        case = generate_experiment_case(metadata, ExperimentVariation(onset_fraction=fraction, severity=0.7))
        run = Supervisor().run(AnalysisRequest(window=case.window, as_of=case.observation_time))
        metrics = {e.metric: e.value for e in run.evidence if e.producer == "A03"}
        truth = (case.fault_started_at - START).total_seconds()
        assert abs(metrics[ONSET_METRIC] - truth) <= 25
        assert metrics[STRENGTH_METRIC] >= 3


def test_steady_normal_windows_have_no_onset():
    for seed in range(5):
        metadata = GenerationMetadata(
            scenario=Scenario.NORMAL,
            count=300,
            seed=seed,
            start=START,
            conditions=OperatingConditions(workload="steady"),
        )
        case = generate_operating_case(metadata)
        run = Supervisor().run(AnalysisRequest(window=case.window, as_of=case.observation_time))
        assert not any(e.metric == ONSET_METRIC for e in run.evidence)


# --- versioned generators -----------------------------------------------------------------


def test_evaluation_manifests_name_their_twin(tmp_path):
    assert TWIN_VERSIONS == {"evaluation-1.0": "dynamic-1.0", "evaluation-1.1": "dynamic-1.1"}
    base = {
        "dataset_id": "tiny",
        "cases": [
            {
                "case_id": f"c{i}",
                "split": split,
                "scenario": "cooling_loss",
                "seed": 9_000 + i,
                "count": 60,
                "start": "2026-01-01T00:00:00Z",
            }
            for i, split in enumerate(("train", "validation", "test"))
        ],
    }
    old = evaluate(ExperimentManifest.model_validate_json(json.dumps(base)), split="test")
    new = evaluate(
        ExperimentManifest.model_validate_json(json.dumps(base | {"generator_version": "evaluation-1.1"})),
        split="test",
    )
    model = lambda report: [r.prediction.model_mae_c for r in report.results if r.method == "mvp12"]  # noqa: E731
    assert model(old) == [pytest.approx(0.0, abs=1e-9)]
    assert model(new)[0] > 0.0


def test_reference_windows_join_training_but_never_the_test_split():
    spec = DatasetSpec(
        dataset_id="mix",
        seeds={
            "train": SplitSeeds(first=1, count=400),
            "validation": SplitSeeds(first=1_000, count=10),
            "test": SplitSeeds(first=2_000, count=400),
        },
    )
    train = sum(uses_reference(spec, "train", seed) for seed in range(1, 401))
    assert 15 <= train <= 70
    assert not any(uses_reference(spec, "test", seed) for seed in range(2_000, 2_400))
    legacy = spec.model_copy(update={"generator_version": "twin-dataset-1.0"})
    assert not any(uses_reference(legacy, "train", seed) for seed in range(1, 401))
    _, case, context = generate_window(spec, 5, reference=True)
    assert context["generator"] == "reference" and len(case.window.samples) == context["count"]
