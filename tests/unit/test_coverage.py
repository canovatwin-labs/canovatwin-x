"""Channel coverage names the fault classes a window can and cannot diagnose."""

import json
import sys

from canovatwin.cli import main
from canovatwin.contracts import AnalysisRequest, FaultCode, TelemetryWindow
from canovatwin.coverage import CHANNELS, FAULT_CHANNELS, channel_coverage, coverage_text
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case


def window(unmeasured=(), empty=(), count=30):
    base = generate_case(Scenario.NORMAL, count=count, seed=1).window
    blank = {name: None for name in (*unmeasured, *empty)}
    return TelemetryWindow(
        source="declared_external" if unmeasured else "synthetic",
        asset_id=base.asset_id,
        samples=tuple(s.model_copy(update=blank) for s in base.samples),
        unmeasured=tuple(unmeasured),
    )


def test_every_class_is_covered_when_all_eleven_channels_are_measured():
    coverage = channel_coverage(window())
    assert coverage.measured == CHANNELS and coverage.physical_diagnosis
    assert [c.fault_code for c in coverage.diagnosable] == list(FaultCode)
    assert coverage.not_diagnosable == ()


def test_one_unmeasured_channel_blocks_physical_diagnosis_and_says_why():
    coverage = channel_coverage(window(unmeasured=("it_load_kw",)))
    assert not coverage.physical_diagnosis
    assert {c.fault_code for c in coverage.diagnosable} == {
        FaultCode.SENSOR_MISSING,
        FaultCode.COMMUNICATION_LOSS,
    }
    by_code = {c.fault_code: c for c in coverage.classes}
    assert by_code[FaultCode.LOAD_SURGE].missing == ("it_load_kw",)
    assert "Kuralın okuduğu kanal ölçülmüyor: IT yükü" in by_code[FaultCode.LOAD_SURGE].reason
    # The mismatch rule's own channels are there; the engine precondition is not.
    mismatch = by_code[FaultCode.FAN_MISMATCH]
    assert mismatch.missing == () and not mismatch.diagnosable
    assert "11 kanalın hepsini istiyor; eksik: IT yükü" in mismatch.reason


def test_the_report_agrees_with_what_the_engine_actually_does():
    # Coverage must not promise more than the analysis delivers.
    # 61 samples: a 30-sample window is too short for a calm result (engine 0.12.0), which
    # is about its length, not its channels.
    for unmeasured in ((), ("humidity_pct",), ("ambient_c", "cooling_kw")):
        w = window(unmeasured=unmeasured, count=61)
        report = Supervisor().run(AnalysisRequest(window=w, as_of=w.samples[-1].timestamp)).report
        assert channel_coverage(w).physical_diagnosis == (report.status != "insufficient_data")


def test_a_channel_without_values_in_this_window_counts_as_not_measured():
    coverage = channel_coverage(window(empty=("cooling_kw",)))
    assert coverage.without_values == ("cooling_kw",) and coverage.declared_unmeasured == ()
    assert "cooling_kw" not in coverage.measured
    assert FaultCode.COOLING_LOSS not in {c.fault_code for c in coverage.diagnosable}


def test_rule_channels_are_real_channels():
    assert all(set(channels) <= set(CHANNELS) for channels in FAULT_CHANNELS.values())
    assert set(FAULT_CHANNELS) == set(FaultCode)


def test_text_lists_both_groups():
    text = coverage_text(channel_coverage(window(unmeasured=("it_load_kw", "humidity_pct"))))
    assert text.splitlines()[0] == "Kanal kapsamı: 9/11 kanal ölçülüyor."
    assert "  Kaynak ölçmüyor: bağıl nem, IT yükü" in text
    assert "Teşhis edilebilen arıza sınıfları:\n  FAULT_F03 Eksik sensör verisi\n  FAULT_F08" in text
    assert "Teşhis edilemeyen arıza sınıfları:\n  FAULT_F01 Fan performans kaybı:" in text


def test_command_line_prints_the_coverage(monkeypatch, capsys, tmp_path):
    path = tmp_path / "request.json"
    w = window()
    path.write_text(AnalysisRequest(window=w, as_of=w.samples[-1].timestamp).model_dump_json())
    monkeypatch.setattr(sys, "argv", ["canovatwin", "--input", str(path)])
    assert main() == 0
    out = capsys.readouterr().out
    assert "Kanal kapsamı: 11/11 kanal ölçülüyor." in out
    assert "Teşhis edilemeyen arıza sınıfları:\n  yok" in out
    monkeypatch.setattr(sys, "argv", ["canovatwin", "--input", str(path), "--format", "json"])
    assert main() == 0
    assert "Kanal kapsamı" not in json.dumps(json.loads(capsys.readouterr().out))
