"""D06 model error by synthetic generator: self-consistency versus a plant that differs.

The reference generator (``canovatwin analyze``) and ``dynamic-1.0`` integrate the same
thermal equation and parameters as the D06 model, so their error only shows
self-consistency. ``dynamic-1.1`` hides thermal capacity/loss drift, a lagged reference
sensor and meter errors from the model.

    .venv/bin/python scripts/experiments/model_error_by_generator.py
"""

from datetime import UTC, datetime
from statistics import fmean, median

from canovatwin.contracts import AnalysisRequest, ResearchInputs
from canovatwin.knowledge import demo_documents
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case

START = datetime(2026, 11, 1, tzinfo=UTC)
SCENARIOS = (
    Scenario.NORMAL,
    Scenario.FAN_LOSS,
    Scenario.COOLING_LOSS,
    Scenario.LOAD_SURGE,
    Scenario.AIRFLOW_RESTRICTION,
    Scenario.FAN_MISMATCH,
)
SEEDS = range(1, 6)
COUNT = 120


def cases(scenario: Scenario, seed: int):
    yield "reference", generate_case(scenario, count=COUNT, seed=seed, start=START)
    for version in ("dynamic-1.0", "dynamic-1.1"):
        metadata = GenerationMetadata(
            generator_version=version,
            scenario=scenario,
            count=COUNT,
            seed=seed,
            start=START,
            conditions=OperatingConditions(),
        )
        yield version, generate_operating_case(metadata)


def main() -> int:
    errors: dict[str, list[float]] = {"reference": [], "dynamic-1.0": [], "dynamic-1.1": []}
    skipped: dict[str, set[str]] = {name: set() for name in errors}
    for scenario in SCENARIOS:
        for seed in SEEDS:
            for name, case in cases(scenario, seed):
                request = AnalysisRequest(
                    window=case.window,
                    as_of=case.observation_time,
                    research=ResearchInputs(documents=demo_documents()),
                )
                run = Supervisor().run(request)
                research = run.report.research if run.report else None
                if research is None or research.model_mae_c is None:
                    # D06 runs only on usable windows with a completed what-if design.
                    skipped[name].add(f"{scenario.value} ({run.report.status if run.report else run.status})")
                    continue
                errors[name].append(research.model_mae_c)
    print(f"{len(SCENARIOS)} scenarios x {len(SEEDS)} seeds, {COUNT} samples, default conditions")
    for name, values in errors.items():
        print(
            f"{name:12} n={len(values):2}  mean MAE={fmean(values):.4f} °C  median={median(values):.4f}"
            f"  min={min(values):.4f}  max={max(values):.4f}  no D06: {', '.join(sorted(skipped[name])) or '-'}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
