"""Engine 0.9.0: per-site constants come from the asset configuration. The declared
sensor resolution floors the frozen rule's step; unconfigured assets and engine 0.8.0
records analyse and replay exactly as before."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.analysis.quality import measurement_step_c, temperature_step_c
from canovatwin.assets import DEFAULT_ASSETS, AssetAnalysis, AssetDefinition
from canovatwin.contracts import AnalysisRequest, TelemetryWindow
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import RecordedAnalysis
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.policy import Policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def mixed_window(workload="cyclic", load=4.2, seed=0, count=120):
    """A 1 °C inlet sensor beside a 0.1 °C reference sensor, in a normal room."""
    case = generate_operating_case(
        GenerationMetadata(
            scenario=Scenario.NORMAL,
            count=count,
            seed=seed,
            start=START,
            conditions=OperatingConditions(workload=workload, baseline_load_kw=load),
        )
    )
    samples = tuple(
        s.model_copy(
            update={"inlet_c": float(round(s.inlet_c)), "reference_inlet_c": round(s.reference_inlet_c, 1)}
        )
        for s in case.window.samples
    )
    return TelemetryWindow(asset_id=case.window.asset_id, samples=samples), case.observation_time


def test_declared_resolution_is_a_floor_for_the_measured_step():
    window, _ = mixed_window()
    # The 1 °C inlet never changes in this steady stretch, so the data shows only 0.1 °C.
    assert temperature_step_c(window.samples) == pytest.approx(0.1)
    assert measurement_step_c(window.samples, Policy()) == pytest.approx(0.1)
    assert measurement_step_c(window.samples, Policy(temperature_resolution_c=1.0)) == 1.0
    # A finer declaration never lowers what the data shows.
    assert measurement_step_c(window.samples, Policy(temperature_resolution_c=0.01)) == pytest.approx(0.1)
    assert measurement_step_c(window.samples, Policy(unchanged_step_factor=None)) is None


def test_declared_resolution_stops_a_false_frozen_alarm():
    window, as_of = mixed_window()
    request = AnalysisRequest(window=window, as_of=as_of)
    before = Supervisor(Policy()).run(request).report
    assert before.status == "insufficient_data"
    assert [o.code for o in before.observations] == ["QUALITY_INLET_UNCHANGED_S"]
    after = Supervisor(Policy(temperature_resolution_c=1.0)).run(request).report
    assert after.status != "insufficient_data"
    assert not any(o.code.endswith("_UNCHANGED_S") for o in after.observations)


def test_declared_resolution_leaves_incident_identity_unchanged(request_factory):
    request = request_factory()
    assert incident_identifier(request, Policy()) == incident_identifier(
        request, Policy(temperature_resolution_c=1.0)
    )


def test_asset_settings_are_empty_by_default_and_map_onto_policy_fields():
    assert all(asset.analysis.policy_overrides() == {} for asset in DEFAULT_ASSETS)
    asset = AssetDefinition.model_validate(
        {
            "asset_id": "site-crah-07",
            "name": "CRAH 07",
            "location": "Salon B",
            "analysis": {"nominal_cooling_kw": 20, "temperature_resolution_c": 0.5, "high_inlet_c": 25},
        }
    )
    overrides = asset.analysis.policy_overrides()
    assert overrides == {"nominal_cooling_kw": 20, "temperature_resolution_c": 0.5, "high_inlet_c": 25}
    # Every setting is a Policy field, so the engine reads it without translation.
    assert set(AssetAnalysis.model_fields) <= set(Policy.model_fields)
    assert Policy.model_validate(Policy().model_dump() | overrides).nominal_cooling_kw == 20


def test_engine_080_records_replay_exactly(tmp_path):
    original = RecordedAnalysis.model_validate_json((FIXTURES / "engine_080_mixed_record.json").read_text())
    assert original.engine_version == "0.8.0"
    assert original.result.report.status == "insufficient_data"
    assert original.policy.temperature_resolution_c is None
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.temperature_resolution_c is None
        # The same incident, analysed with the site's declared 1 °C resolution.
        fresh = service.analyze(
            original.request, policy=Policy(temperature_resolution_c=1.0), actor="test"
        ).result
        assert fresh.report.status != "insufficient_data"
        assert fresh.incident_id == original.result.incident_id


def test_engine_080_replay_switches_only_the_resolution_off():
    policy = replay_policy(Policy(temperature_resolution_c=1.0), "0.8.0")
    assert policy.temperature_resolution_c is None
    assert policy.unchanged_step_factor == Policy().unchanged_step_factor
    for older in ("0.7.0", "0.6.1"):
        assert replay_policy(Policy(temperature_resolution_c=1.0), older).temperature_resolution_c is None
