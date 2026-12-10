"""Re-measure the external review's conditions on the current engine.

Prints the numbers quoted in docs/THESIS_CONCLUSION.md: frozen temperature sensors,
coarse sensor resolution, normal operation near cooling capacity, fan loss under hard
conditions, small inlet sensor offsets, a four-channel site export (engines 0.10.0 and
0.11.0), the panel's fan confidence band, how small a cooling loss a four-channel export
still shows (buyer round 3, B6) and what a calm result needs (system audit, engines 0.12.0
and 0.13.0). Synthetic data only; nothing here is a field result.

    .venv/bin/python scripts/experiments/review_conditions.py \
        [frozen|resolution|mixed|capacity|fan|bias|partial|fanband|severity|calm|long ...]
"""

import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from itertools import product
from statistics import fmean

from canovatwin.analysis.quality import unchanged_metrics, unchanged_s
from canovatwin.contracts import AnalysisRequest, ResearchInputs, TelemetryWindow
from canovatwin.dataset_intake.models import Channel
from canovatwin.dataset_intake.upload import intake_limits, upload_window
from canovatwin.knowledge import demo_documents
from canovatwin.operating import (
    ExperimentVariation,
    GenerationMetadata,
    OperatingConditions,
    generate_experiment_case,
    generate_operating_case,
)
from canovatwin.policy import Policy, default_policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
DOCUMENTS = demo_documents()
HARSH = OperatingConditions(workload="batch", baseline_load_kw=7.5, ambient_c=39, fan_response_s=18)
PAIRS = (("inlet_c", "reference_inlet_c"), ("reference_inlet_c", "inlet_c"))


def case(scenario, seed, conditions=None, variation=None, count=360):
    metadata = GenerationMetadata(
        scenario=scenario, count=count, seed=seed, start=START, conditions=conditions or OperatingConditions()
    )
    return generate_experiment_case(metadata, variation) if variation else generate_operating_case(metadata)


def report(window, as_of):
    request = AnalysisRequest(window=window, as_of=as_of, research=ResearchInputs(documents=DOCUMENTS))
    return Supervisor().run(request).report


def changed(window, update):
    return TelemetryWindow(
        asset_id=window.asset_id, samples=tuple(update(i, s) for i, s in enumerate(window.samples))
    )


def rounded(samples, resolution):
    if resolution is None:
        return samples
    return tuple(
        s.model_copy(
            update={
                field: round(getattr(s, field) / resolution) * resolution
                for field in ("inlet_c", "reference_inlet_c")
            }
        )
        for s in samples
    )


def normal_windows():
    """884 normal 600-sample windows: reference generator and both dynamic generators."""
    for seed in range(20):
        yield generate_case(Scenario.NORMAL, count=600, seed=seed, start=START).window
    grid = product(("steady", "cyclic", "batch"), (2.0, 4.2, 6.0, 8.0), (18.0, 30.0, 40.0), (1.0, 6.0, 20.0))
    for (workload, load, ambient, fan), version, noise, seed in product(
        grid, ("dynamic-1.0", "dynamic-1.1"), (0.0, 0.04), range(2)
    ):
        metadata = GenerationMetadata(
            generator_version=version,
            scenario=Scenario.NORMAL,
            count=600,
            seed=seed,
            start=START,
            conditions=OperatingConditions(
                workload=workload, baseline_load_kw=load, ambient_c=ambient, fan_response_s=fan
            ),
        )
        yield generate_experiment_case(metadata, ExperimentVariation(sensor_noise_c=noise)).window


def frozen():
    print("## Frozen temperature sensor")
    policy = Policy()
    windows = list(normal_windows())
    for resolution, companion in product((None, 0.1), (0.0, 0.2, policy.unchanged_companion_c)):
        longest = max(
            unchanged_s(rounded(w.samples, resolution), field, other, companion)
            for w in windows
            for field, other in PAIRS
        )
        print(
            f"normal windows {len(windows)}, resolution {resolution} C, companion >= {companion} C: longest {longest:.0f} s"
        )
    for field in ("inlet_c", "reference_inlet_c"):
        statuses = Counter()
        for seed in range(20):
            c = case(Scenario.NORMAL, seed)
            value = getattr(c.window.samples[30], field)
            window = changed(
                c.window, lambda i, s, f=field, v=value: s.model_copy(update={f: v}) if i > 30 else s
            )
            statuses[report(window, c.observation_time).status] += 1
        print(f"{field} frozen after sample 30, seeds 0-19: {dict(statuses)}")


def frozen_after(samples, field, index=30):
    value = getattr(samples[index], field)
    return tuple(s.model_copy(update={field: value}) if i > index else s for i, s in enumerate(samples))


def alarms(samples, policy):
    metrics = unchanged_metrics(samples, policy)
    return any(metrics[f"{f.removesuffix('_c')}_unchanged_s"][0] >= policy.max_unchanged_s for f, _ in PAIRS)


def resolution():
    print("## Sensor resolution: false alarms and real freezes (inlet and reference rounded)")
    grid = [
        case(Scenario.NORMAL, seed, OperatingConditions(workload=workload, baseline_load_kw=load)).window
        for workload, load, seed in product(("steady", "cyclic", "batch"), (4.2, 7.0), range(20))
    ]
    normal = [w.samples for w in normal_windows()]
    rules = (
        ("0.7.0 fixed 0.25 C", Policy(unchanged_step_factor=None)),
        ("2 steps (rejected)", Policy(unchanged_step_factor=2.0)),
        ("0.8.0 3 steps", Policy()),
    )
    for res in (None, 0.1, 0.5, 1.0):
        for name, policy in rules:
            false_grid = sum(alarms(rounded(w.samples, res), policy) for w in grid)
            false_normal = sum(alarms(rounded(samples, res), policy) for samples in normal)
            caught = [
                sum(alarms(frozen_after(rounded(w.samples, res), field), policy) for w in grid)
                for field, _ in PAIRS
            ]
            print(
                f"resolution {res} C, {name}: false alarms {false_grid}/{len(grid)} review grid, "
                f"{false_normal}/{len(normal)} normal set; freeze after sample 30 caught "
                f"inlet {caught[0]}/{len(grid)}, reference {caught[1]}/{len(grid)}"
            )
    print("Review grid as reports (engine default policy): 'insufficient data' / 'needs review'")
    for res in (None, 0.5, 1.0):
        counts = []
        for workload, load in product(("steady", "cyclic", "batch"), (4.2, 7.0)):
            statuses = Counter()
            for seed in range(20):
                c = case(Scenario.NORMAL, seed, OperatingConditions(workload=workload, baseline_load_kw=load))
                window = TelemetryWindow(asset_id=c.window.asset_id, samples=rounded(c.window.samples, res))
                statuses[report(window, c.observation_time).status] += 1
            counts.append(f"{workload} {load} kW {statuses['insufficient_data']}/{statuses['needs_review']}")
        print(f"resolution {res} C: " + ", ".join(counts))


def mixed_resolution():
    print("## Mixed resolution: inlet 1 C, reference 0.1 C (engine 0.9.0 asset setting)")
    grid = [
        case(Scenario.NORMAL, seed, OperatingConditions(workload=workload, baseline_load_kw=load)).window
        for workload, load, seed in product(("steady", "cyclic", "batch"), (4.2, 7.0), range(20))
    ]
    windows = [
        tuple(
            s.model_copy(
                update={
                    "inlet_c": float(round(s.inlet_c)),
                    "reference_inlet_c": round(s.reference_inlet_c, 1),
                }
            )
            for s in w.samples
        )
        for w in grid
    ]
    for name, policy in (
        ("step from data", Policy()),
        ("declared 1.0 C", Policy(temperature_resolution_c=1.0)),
    ):
        false = sum(alarms(samples, policy) for samples in windows)
        caught = [
            sum(alarms(frozen_after(samples, field), policy) for samples in windows) for field, _ in PAIRS
        ]
        print(
            f"{name}: false alarms {false}/{len(windows)}; freeze after sample 30 caught "
            f"inlet {caught[0]}/{len(windows)}, reference {caught[1]}/{len(windows)}"
        )


def capacity():
    print("## Normal operation near cooling capacity")
    causeless, explained, ratios = 0, 0, []
    for workload, load, seed in product(
        ("steady", "cyclic", "batch"), (5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0), range(20)
    ):
        c = case(Scenario.NORMAL, seed, OperatingConditions(workload=workload, baseline_load_kw=load))
        r = report(c.window, c.observation_time)
        if r.status == "needs_review" and not r.hypotheses:
            causeless += 1
            ratios.append(fmean(s.it_load_kw for s in c.window.samples[-120:]) / 10)
            explained += any(o.code == "COOLING_CAPACITY_LIMIT" for o in r.observations)
    print(
        f"420 normal windows: {causeless} 'needs review' without a candidate; lowest load/capacity {min(ratios):.3f}"
    )
    print(f"of those, named 'Soğutma kapasitesi sınırda': {explained}/{causeless}")


def fan():
    print("## Fan loss under hard conditions (top candidate)")
    rows = (
        ("default", range(30), {}),
        ("batch 7.5 kW 39 C fan 18 s", range(30), {"conditions": HARSH}),
        ("batch 7.5 kW 39 C fan 18 s", range(42, 72), {"conditions": HARSH}),
        ("onset 80%", range(30), {"variation": ExperimentVariation(onset_fraction=0.8)}),
        (
            "hard + onset 80%",
            range(30),
            {"conditions": HARSH, "variation": ExperimentVariation(onset_fraction=0.8)},
        ),
    )
    for scenario in (Scenario.FAN_LOSS, Scenario.FAN_MISMATCH):
        for label, seeds, options in rows:
            top, absent = Counter(), 0
            for seed in seeds:
                c = case(scenario, seed, **options)
                codes = [h.fault_code.value for h in report(c.window, c.observation_time).hypotheses]
                top[codes[0] if codes else "-"] += 1
                absent += "FAULT_F01" not in codes
            print(
                f"{scenario.value}, {label}, seeds {seeds.start}-{seeds.stop - 1}: {dict(top)}; fan loss not listed {absent}"
            )


def bias():
    print("## Inlet sensor offset added after sample 120 (normal, default conditions)")
    for offset in (0.3, 0.5, 1.0, 2.0):
        statuses, top = Counter(), Counter()
        for seed in range(20):
            c = case(Scenario.NORMAL, seed)
            window = changed(
                c.window,
                lambda i, s, o=offset: s.model_copy(update={"inlet_c": s.inlet_c + o}) if i >= 120 else s,
            )
            r = report(window, c.observation_time)
            statuses[r.status] += 1
            top[r.hypotheses[0].fault_code.value if r.hypotheses else "-"] += 1
        print(f"+{offset} C, seeds 0-19: {dict(statuses)}; top {dict(top)}")


# The four channels a typical site export carries, read through the panel's CSV path.
SITE_EXPORT = {"inlet_c": "degC", "return_c": "degC", "supply_c": "degC", "it_load_kw": "kW"}


def site_export(window, older=None, step_s=1.0):
    """Analyse the window as a CSV with only SITE_EXPORT, the way the CSV route does.

    ``older`` names an engine whose rules to use (its records' replay policy); ``step_s``
    reads the rows as that many seconds apart, with the route's limits for that interval.
    """
    lines = ["zaman," + ",".join(SITE_EXPORT)]
    lines += [
        (window.samples[0].timestamp + timedelta(seconds=step_s * i)).isoformat()
        + ","
        + ",".join("" if getattr(s, c) is None else repr(getattr(s, c)) for c in SITE_EXPORT)
        for i, s in enumerate(window.samples)
    ]
    upload = upload_window(
        ("\n".join(lines) + "\n").encode(),
        timestamp_column="zaman",
        channels={name: Channel(column=name, unit=unit) for name, unit in SITE_EXPORT.items()},
        asset_id=window.asset_id,
    )
    request = AnalysisRequest(window=upload, as_of=upload.samples[-1].timestamp)
    policy = Policy.model_validate(default_policy(request).model_dump() | intake_limits(step_s, upload))
    if older:
        policy = replay_policy(policy, older)
    return Supervisor(policy).run(request).report


def calm():
    """System audit, findings 2 and 3: four-channel files that engine 0.11.0 called calm.

    Default normal window, seeds 0-19, analysed through the CSV route with the engine
    0.11.0 rules and with the current ones. "calm" counts PARTIAL_CLEAR reports.
    """
    print("## What a calm result needs: four-channel export, default normal, seeds 0-19")
    edits = {
        "unchanged file": lambda w: w,
        "inlet frozen after sample 30": lambda w: changed_from(
            w, 31, lambda s, first: {"inlet_c": first.inlet_c}
        ),
        "inlet 28 degC lower (about -5 degC)": lambda w: changed_from(
            w, 0, lambda s, _: {"inlet_c": s.inlet_c - 28}
        ),
        "supply equals return": lambda w: changed_from(w, 0, lambda s, _: {"supply_c": s.return_c}),
        "first 3 rows": lambda w: w.model_copy(update={"samples": w.samples[:3]}),
        "first 30 rows (29 s)": lambda w: w.model_copy(update={"samples": w.samples[:30]}),
        "first 61 rows (60 s)": lambda w: w.model_copy(update={"samples": w.samples[:61]}),
    }
    for label, edit in edits.items():
        results = {}
        for engine in ("0.11.0", None):
            statuses, calm_count, codes = Counter(), 0, Counter()
            for seed in range(20):
                r = site_export(edit(case(Scenario.NORMAL, seed).window), engine)
                statuses[r.status] += 1
                calm_count += any(o.code == "PARTIAL_CLEAR" for o in r.observations)
                codes.update(o.code for o in r.observations if o.code != "QUALITY_UNMEASURED_CHANNELS")
            results[engine or ENGINE_VERSION] = (
                f"{dict(statuses)} calm {calm_count}/20 {dict(sorted(codes.items()))}"
            )
        print(f"{label}: " + "; ".join(f"engine {k}: {v}" for k, v in results.items()))


def long_window():
    """System audit, finding 11: 600 rows read one an hour (25 days), seeds 0-19.

    The rise rule compares the window's first and last third (200 rows, about 8 days here).
    Engine 0.12.0 rules against the current ones; "calm" counts PARTIAL_CLEAR reports.
    """
    print("## Long windows: four-channel export, default normal, 600 rows, seeds 0-19")
    edits = {
        "hourly, unchanged": (3600, lambda w: w),
        "hourly, inlet +3 degC for the last 24 rows (1 day)": (
            3600,
            lambda w: changed_from(w, 576, lambda s, _: {"inlet_c": s.inlet_c + 3}),
        ),
        "hourly, inlet +2 degC for the last 72 rows (3 days)": (
            3600,
            lambda w: changed_from(w, 528, lambda s, _: {"inlet_c": s.inlet_c + 2}),
        ),
        "hourly, inlet +3 degC for the last 200 rows (8 days)": (
            3600,
            lambda w: changed_from(w, 400, lambda s, _: {"inlet_c": s.inlet_c + 3}),
        ),
        "one row a minute (10 h), unchanged": (60, lambda w: w),
        "one row a minute, inlet +3 degC for the last 60 rows (1 h)": (
            60,
            lambda w: changed_from(w, 540, lambda s, _: {"inlet_c": s.inlet_c + 3}),
        ),
        "one row every 72 s (12 h), unchanged": (72, lambda w: w),
        "one row every 73 s (12.1 h), unchanged": (73, lambda w: w),
    }
    for label, (step_s, edit) in edits.items():
        results = {}
        for engine in ("0.12.0", None):
            statuses, calm_count, codes = Counter(), 0, Counter()
            for seed in range(20):
                window = edit(case(Scenario.NORMAL, seed, count=600).window)
                r = site_export(window, engine, step_s)
                statuses[r.status] += 1
                calm_count += any(o.code == "PARTIAL_CLEAR" for o in r.observations)
                codes.update(o.code for o in r.observations if o.code != "QUALITY_UNMEASURED_CHANNELS")
            results[engine or ENGINE_VERSION] = (
                f"{dict(statuses)} calm {calm_count}/20 {dict(sorted(codes.items()))}"
            )
        print(f"{label}: " + "; ".join(f"engine {k}: {v}" for k, v in results.items()))


def changed_from(window, index, update):
    """Apply ``update(sample, sample_at_index - 1)`` to every sample from ``index`` on."""
    first = window.samples[max(0, index - 1)]
    return window.model_copy(
        update={
            "samples": tuple(
                s.model_copy(update=update(s, first)) if i >= index else s
                for i, s in enumerate(window.samples)
            )
        }
    )


def partial():
    print("## Four-channel site export: inlet, return, supply, IT load (seeds 0-19)")
    for label, conditions in (("default", None), ("hard", HARSH)):
        for count in (360, 600):
            for scenario in Scenario:
                statuses, notes, full, both = Counter(), Counter(), Counter(), 0
                for seed in range(20):
                    c = case(scenario, seed, conditions, count=count)
                    r = site_export(c.window)
                    statuses[r.status] += 1
                    codes = {o.code for o in r.observations}
                    notes.update(
                        code
                        for code in codes
                        if code.startswith("MEASURED_") or code in ("COOLING_CAPACITY_LIMIT", "PARTIAL_CLEAR")
                    )
                    if scenario is Scenario.NORMAL:
                        # The same window with all 11 channels: does a site export flag what it would not?
                        status = report(c.window, c.observation_time).status
                        full[status] += 1
                        both += status == r.status == "needs_review"
                extra = (
                    f"; all 11 channels {dict(full)}, both 'needs_review' {both}"
                    if scenario is Scenario.NORMAL
                    else ""
                )
                print(
                    f"{label}, {count} rows, {scenario.value}: {dict(statuses)}; notes {dict(notes)}{extra}"
                )


def probability(run, hypothesis):
    evidence = {e.evidence_id: e for e in run.evidence}
    values = [
        evidence[i].value
        for i in hypothesis.supporting_evidence
        if evidence[i].metric.startswith("signature_p_")
    ]
    return max(values) if values else None


def band(p, capped):
    """web/src/Report.tsx confidenceLevel."""
    if p is None:
        return "-"
    return ("Orta" if capped else "Yüksek") if p >= 0.8 else "Orta" if p >= 0.5 else "Düşük"


def fanband():
    print("## Top candidate band before and after the panel's fan cap (seeds 0-19)")
    late = ExperimentVariation(onset_fraction=0.8)
    rows = (
        ("hard", {"conditions": HARSH}),
        ("onset 80%", {"variation": late}),
        ("hard + onset 80%", {"conditions": HARSH, "variation": late}),
    )
    for scenario in (Scenario.FAN_LOSS, Scenario.FAN_MISMATCH):
        for label, options in rows:
            before, after = Counter(), Counter()
            for seed in range(20):
                c = case(scenario, seed, **options)
                run = Supervisor().run(
                    AnalysisRequest(
                        window=c.window,
                        as_of=c.observation_time,
                        research=ResearchInputs(documents=DOCUMENTS),
                    )
                )
                hypotheses = run.report.hypotheses
                if not hypotheses:
                    before["-"] += 1
                    after["-"] += 1
                    continue
                top = hypotheses[0].fault_code.value
                lead = {h.fault_code.value for h in hypotheses[:2]}
                # web/src/Report.tsx fanConfidenceCapped
                capped = top == "FAULT_F07" or (top == "FAULT_F01" and {"FAULT_F01", "FAULT_F07"} <= lead)
                p = probability(run, hypotheses[0])
                before[(top, band(p, False))] += 1
                after[(top, band(p, capped))] += 1
            print(f"{scenario.value}, {label}: before {dict(before)}; after {dict(after)}")


def severity():
    """Buyer round 3, B6: the smallest cooling loss a four-channel export still flags.

    A missed fault is not silent noise since engine 0.11.0: the window reads "nothing on
    the measured channels" (PARTIAL_CLEAR) and its incident is created closed.
    """
    print(
        "## Cooling loss by severity: four-channel export vs all 11 channels (default, 360 rows, seeds 0-19)"
    )
    for level in (1.0, 0.75, 0.5, 0.4, 0.3, 0.25):
        partial_status, calm, full_status = Counter(), 0, Counter()
        for seed in range(20):
            c = case(Scenario.COOLING_LOSS, seed, variation=ExperimentVariation(severity=level))
            r = site_export(c.window)
            partial_status[r.status] += 1
            calm += any(o.code == "PARTIAL_CLEAR" for o in r.observations)
            full_status[report(c.window, c.observation_time).status] += 1
        print(
            f"severity {level}: four channels {dict(partial_status)} (PARTIAL_CLEAR {calm}); "
            f"all 11 channels {dict(full_status)}"
        )


SECTIONS = {
    "frozen": frozen,
    "resolution": resolution,
    "mixed": mixed_resolution,
    "capacity": capacity,
    "fan": fan,
    "bias": bias,
    "partial": partial,
    "fanband": fanband,
    "severity": severity,
    "calm": calm,
    "long": long_window,
}

if __name__ == "__main__":
    print(f"Engine {ENGINE_VERSION}")
    for name in sys.argv[1:] or SECTIONS:
        SECTIONS[name]()
