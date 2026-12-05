"""Measure the fan step test in the digital twin (docs/THESIS_CONCLUSION.md, section 2).

For fan performance loss and fan command/feedback mismatch, the fan command is lowered by
30 percentage points for 60 s, from second 270 of a 360-sample window (the fault starts
at second 120). Twenty seeds per case, default and hard operating conditions, full and
half fault severity. Decision rules are fixed in canovatwin.evaluation.fan_step.
Synthetic only; nothing here is a field result.

    .venv/bin/python scripts/experiments/fan_step_test.py
"""

from datetime import UTC, datetime
from math import sqrt

from canovatwin.evaluation.fan_step import FOLLOWS_GAIN, PROPORTIONAL_RATIO, run_step_test
from canovatwin.operating import ExperimentVariation, GenerationMetadata, OperatingConditions
from canovatwin.telemetry import Scenario
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
HARSH = OperatingConditions(workload="batch", baseline_load_kw=7.5, ambient_c=39, fan_response_s=18)
CONDITIONS = (("varsayılan", OperatingConditions()), ("zor", HARSH))
SEEDS = range(20)
STEP = {"command_step_pct": -30.0, "command_step_fraction": 0.75, "command_step_s": 60}
TRUTH = {Scenario.FAN_LOSS: "fan_loss", Scenario.FAN_MISMATCH: "fan_mismatch"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def responses(conditions: OperatingConditions, severity: float):
    for scenario, truth in TRUTH.items():
        for seed in SEEDS:
            metadata = GenerationMetadata(
                scenario=scenario, count=360, seed=seed, start=START, conditions=conditions
            )
            yield truth, run_step_test(metadata, ExperimentVariation(severity=severity, **STEP))


def main() -> None:
    print(
        f"Engine {ENGINE_VERSION}; rules: follows gain >= {FOLLOWS_GAIN}, proportional >= {PROPORTIONAL_RATIO}"
    )
    for label, conditions in CONDITIONS:
        for severity in (1.0, 0.5):
            results = list(responses(conditions, severity))
            for truth in TRUTH.values():
                gains = [r.gain for t, r in results if t == truth]
                ratios = [r.proportional_gain for t, r in results if t == truth]
                print(
                    f"{label}, şiddet {severity}: {truth} gain {min(gains):.2f}–{max(gains):.2f}, "
                    f"proportional {min(ratios):.2f}–{max(ratios):.2f}"
                )
            for rule in ("follows", "proportional"):
                per = {
                    truth: sum(r.verdict(rule) == truth for t, r in results if t == truth)
                    for truth in TRUTH.values()
                }
                correct = sum(per.values())
                low, high = wilson(correct, len(results))
                print(
                    f"  {rule}: fan_loss {per['fan_loss']}/20, fan_mismatch {per['fan_mismatch']}/20, "
                    f"total {correct}/{len(results)} (95% {low:.2f}–{high:.2f})"
                )


if __name__ == "__main__":
    main()
