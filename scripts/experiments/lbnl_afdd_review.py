"""Run CanovaTwin X on the public LBNL AFDD experimental data set (OpenEI 910).

Source: https://data.openei.org/submissions/910 (DOI 10.25984/1824861), CC BY 4.0.
Download the ZIP yourself and extract it. This script never fetches anything:

    .venv/bin/python scripts/experiments/lbnl_afdd_review.py RAW_DIR --output-dir OUT

Only the physical-experiment files are used: FLEXLAB SZCAV/SZVAV (LBNL), ERS MZVAV-2-1
(ASHRAE RP-1312) and the ORNL FRP-2 RTU. The simulated files (MZVAV-1, MZVAV-2-2) are
skipped on purpose. Each day becomes one 600-minute occupied window (08:00-17:59 local).
The day label is the publisher's "Fault Detection Ground Truth" column.

Two channel mappings are run:
- strict: only channels whose physical meaning matches the contract (supply, return,
  outdoor air temperature, fan speed command, RTU airflow). Everything else stays null.
- proxy: strict plus inlet_c <- supply air temperature, an explicit cold-aisle analogy that
  a data-centre analysis would need. It is a sensitivity check, not a semantic match.

Channels a facility never measures are declared in TelemetryWindow.unmeasured, so the
quality gate abstains instead of reporting them as lost sensors. --no-declare-unmeasured
reproduces the first run, before that declaration existed.

Ground truth is never given to the methods; it is joined only when scoring.

The report also lists, per file and mapping, which fault classes the measured channels
can and cannot diagnose (canovatwin.coverage), and prints that list.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, time
from math import sqrt
from pathlib import Path
from zoneinfo import ZoneInfo

from canovatwin.analysis.quality import BOUNDS
from canovatwin.contracts import AnalysisRequest, ResearchInputs, SensorSample, TelemetryWindow
from canovatwin.coverage import channel_coverage, coverage_text
from canovatwin.evaluation.baseline import predict_threshold
from canovatwin.knowledge import demo_documents
from canovatwin.policy import Policy
from canovatwin.supervisor import Supervisor

F_TO_C = lambda value: (value - 32) * 5 / 9  # noqa: E731
CFM_TO_M3S = 0.000471947
WINDOW = (time(8, 0), time(17, 59))
ALARM = {"needs_review", "insufficient_data"}

# Publisher time zones are not stated in the CSVs; these are declared interpretations.
FILES = {
    "SZCAV": ("LBNL FLEXLAB X3A, Berkeley CA", "America/Los_Angeles", "AHU"),
    "SZVAV": ("LBNL FLEXLAB X3A, Berkeley CA", "America/Los_Angeles", "AHU"),
    "MZVAV-2-1": ("ASHRAE RP-1312 ERS AHU-A, Ankeny IA", "America/Chicago", "AHU"),
    "RTU": ("ORNL FRP-2 rooftop unit, Oak Ridge TN", "America/New_York", "RTU"),
}

# Fault descriptions from the publisher's inventory (Tables 2-2, 3-3, 3-4, 4-3).
FAULTS = {
    "SZCAV": {
        "2017-03-11": "cooling coil valve stuck fully closed",
        "2017-03-12": "cooling coil valve stuck fully open",
        "2017-03-15": "cooling coil valve leaking 5%",
        "2017-03-16": "cooling coil valve leaking 50%",
        "2017-03-18": "OA damper stuck fully open",
        "2017-03-19": "OA damper stuck 50%",
        "2017-03-20": "OA damper leaking 20%",
        "2017-03-21": "OA damper leaking 50%",
        "2017-03-22": "heating coil valve leaking 5%",
        "2017-03-23": "heating coil valve leaking 40%",
        "2017-03-24": "heating coil valve stuck fully closed",
        "2017-03-25": "heating coil valve stuck fully open",
        "2017-03-26": "heating coil valve stuck 50%",
        "2017-03-31": "cooling coil valve stuck 50%",
    },
    "SZVAV": {
        "2017-09-11": "cooling coil valve leaking 50%",
        "2017-09-12": "heating coil valve leaking 40%",
        "2017-09-14": "heating coil valve stuck fully open",
        "2017-09-15": "heating coil valve stuck 50%",
        "2017-09-18": "OA damper stuck at minimum",
        "2017-09-19": "OA damper stuck fully open",
        "2017-09-22": "cooling coil valve stuck fully open",
    },
    "MZVAV-2-1": {
        "2007-08-28": "heating coil valve leaking 0.4 GPM",
        "2007-08-29": "heating coil valve leaking 1.0 GPM",
        "2007-08-30": "inventory: heating coil leaking 2.0 GPM; CSV label says unfaulted",
    },
    "RTU": {
        "2017-08-27": "condenser fouling 25%",
        "2017-08-29": "condenser fouling 50%",
        "2017-12-01": "HVAC setback delayed onset",
        "2017-12-03": "HVAC setback early termination",
        "2017-12-07": "excessive infiltration +20%",
        "2017-12-14": "excessive infiltration +40%",
        "2017-12-20": "no overnight HVAC setback",
        "2018-02-07": "lighting setback delayed onset",
        "2018-02-09": "lighting setback early termination",
    },
}

# Which inventory fault families touch the cooling path this project models.
COOLING_RELATED = ("cooling coil valve", "condenser fouling")


def family(description: str) -> str:
    for key in ("cooling coil valve", "heating coil valve", "OA damper", "condenser fouling"):
        if key in description:
            return key
    return "other / unlisted"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(c - h, 3), round(c + h, 3)


def number(row: dict, column: str) -> float | None:
    raw = row[column].strip()
    # The publisher writes missing readings as "NA" or an empty cell; both stay missing.
    return None if raw in ("", "NA", "NaN") else float(raw)


def to_sample(name: str, kind: str, row: dict, stamp: datetime, index: int, mapping: str) -> SensorSample:
    temp = lambda column: None if (v := number(row, column)) is None else F_TO_C(v)  # noqa: E731
    if kind == "AHU":
        supply = temp("AHU: Supply Air Temperature")
        fan = number(row, "AHU: Supply Air Fan Speed Control Signal")
        values = {
            "supply_c": supply,
            "return_c": temp("AHU: Return Air Temperature"),
            "ambient_c": temp("AHU: Outdoor Air Temperature"),
            "fan_command_pct": None if fan is None else fan * 100,
            "airflow_m3s": None,
        }
    else:
        supply = temp("RTU: Supply Air Temperature")
        flow = number(row, "RTU: Supply Air Volumetric Flow Rate")
        values = {
            "supply_c": supply,
            "return_c": temp("RTU: Return Air Temperature"),
            "ambient_c": None,
            "fan_command_pct": None,
            "airflow_m3s": None if flow is None else flow * CFM_TO_M3S,
        }
    return SensorSample(
        sample_id=f"{name.lower()}-{index:06d}",
        timestamp=stamp,
        inlet_c=supply if mapping == "proxy" else None,
        reference_inlet_c=None,
        humidity_pct=None,
        fan_feedback_pct=None,
        it_load_kw=None,
        cooling_kw=None,
        **values,
    )


def unmeasured(kind: str, mapping: str) -> tuple[str, ...]:
    """Channels this facility never measures, declared so they are not read as lost sensors."""
    absent = ["reference_inlet_c", "humidity_pct", "fan_feedback_pct", "it_load_kw", "cooling_kw"]
    absent += ["airflow_m3s"] if kind == "AHU" else ["ambient_c", "fan_command_pct"]
    if mapping == "strict":
        absent.append("inlet_c")
    return tuple(name for name in BOUNDS if name in absent)


def daily_rows(path: Path, zone: ZoneInfo):
    days: dict[str, list[tuple[datetime, dict, int]]] = defaultdict(list)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        reader.fieldnames = [field.strip() for field in reader.fieldnames]
        for index, row in enumerate(reader):
            row = {key.strip(): value for key, value in row.items()}
            stamp_text = row.get("Datetime") or row["Timestamp"]
            local = datetime.strptime(stamp_text.strip(), "%m/%d/%Y %H:%M").replace(tzinfo=zone)
            if WINDOW[0] <= local.time() <= WINDOW[1]:
                days[local.date().isoformat()].append((local, row, index))
    return days


def run_method(method: str, window: TelemetryWindow) -> dict:
    request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
    if method == "threshold":
        prediction = predict_threshold(request)
        return {"status": prediction.status, "candidates": [str(code) for code in prediction.predicted]}
    research = ResearchInputs(documents=demo_documents()) if method == "mvp12" else None
    policy = Policy(max_gap_s=90.0, max_window_s=36_000.0)
    run = Supervisor(policy).run(AnalysisRequest(window=window, as_of=request.as_of, research=research))
    if run.status == "blocked":
        return {"status": "blocked", "candidates": [], "failure": run.failure.code}
    report = run.report
    issues = [
        issue.code
        for output in run.outputs
        if output.payload.kind == "quality"
        for issue in output.payload.issues
    ]
    return {
        "status": report.status,
        "candidates": [str(h.fault_code) for h in report.hypotheses],
        "observations": [str(o.code) for o in report.observations],
        "quality_issues": issues,
    }


def score(rows: list[dict]) -> dict:
    faulted = [r for r in rows if r["label"] == 1]
    normal = [r for r in rows if r["label"] == 0]
    cooling = [r for r in faulted if r["family"] in COOLING_RELATED]
    alarms = lambda items, statuses: sum(r["status"] in statuses for r in items)  # noqa: E731
    summary = {"days": len(rows), "faulted": len(faulted), "unfaulted": len(normal)}
    for name, statuses in (("any_alarm", ALARM), ("needs_review", {"needs_review"})):
        k_f, k_n, k_c = alarms(faulted, statuses), alarms(normal, statuses), alarms(cooling, statuses)
        summary[name] = {
            "recall": f"{k_f}/{len(faulted)}",
            "recall_ci95": wilson(k_f, len(faulted)),
            "cooling_fault_recall": f"{k_c}/{len(cooling)}",
            "false_alarms": f"{k_n}/{len(normal)}",
            "false_alarm_ci95": wilson(k_n, len(normal)),
        }
    summary["status_counts"] = dict(Counter(r["status"] for r in rows))
    summary["candidate_days"] = dict(Counter(code for r in rows for code in set(r["candidates"])))
    summary["quality_issue_days"] = dict(
        Counter(code for r in rows for code in set(r.get("quality_issues", ())))
    )
    return summary


def setpoint_band_check(raw_dir: Path) -> list[dict]:
    """Descriptive data check, not a CanovaTwin method: how far supply air leaves its setpoint band.

    FLEXLAB files carry SAT heating/cooling setpoints. For each occupied window this reports the
    mean excursion outside [heating, cooling] setpoint in K and the share of minutes above 1 K.
    It shows whether a fault is visible in the data at all; any threshold on it was chosen after
    looking at these days and is exploratory.
    """
    rows = []
    for name in ("SZCAV", "SZVAV"):
        zone = ZoneInfo(FILES[name][1])
        for day, entries in sorted(daily_rows(raw_dir / f"{name}.csv", zone).items()):
            excursions, valve = [], []
            for _, row, _ in entries:
                sat = number(row, "AHU: Supply Air Temperature")
                cooling = number(row, "AHU: Supply Air Temperature Cooling Set Point")
                heating = number(row, "AHU: Supply Air Temperature Heating Set Point")
                if None in (sat, cooling, heating):
                    continue
                excursions.append(max(0.0, (sat - cooling) * 5 / 9, (heating - sat) * 5 / 9))
                valve.append(number(row, "AHU: Cooling Coil Valve Control Signal") or 0.0)
            label = max(int(row["Fault Detection Ground Truth"]) for _, row, _ in entries)
            rows.append(
                {
                    "file": name,
                    "day": day,
                    "label": label,
                    "fault": FAULTS[name].get(day, "unfaulted"),
                    "minutes": len(excursions),
                    "mean_excursion_k": round(sum(excursions) / len(excursions), 2),
                    "share_above_1k": round(sum(e > 1 for e in excursions) / len(excursions), 2),
                    "mean_cooling_valve": round(sum(valve) / len(valve), 2),
                }
            )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("raw_dir", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--no-declare-unmeasured",
        dest="declare_unmeasured",
        action="store_false",
        help="reproduce the first run: leave never-measured channels undeclared",
    )
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error("output directory exists; choose a new one")
    sources, results = {}, []
    coverage: dict[str, dict] = {}
    for name, (facility, zone_name, kind) in FILES.items():
        path = args.raw_dir / f"{name}.csv"
        sources[name] = {
            "facility": facility,
            "time_zone_interpretation": zone_name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for day, entries in sorted(daily_rows(path, ZoneInfo(zone_name)).items()):
            if len(entries) != 600:
                results.append({"file": name, "day": day, "skipped": f"{len(entries)} rows in window"})
                continue
            label = max(int(row["Fault Detection Ground Truth"]) for _, row, _ in entries)
            description = FAULTS[name].get(day, "unlisted in inventory" if label else "unfaulted")
            for mapping in ("strict", "proxy"):
                samples = tuple(
                    to_sample(name, kind, row, stamp, index, mapping) for stamp, row, index in entries
                )
                window = TelemetryWindow(
                    source="declared_external",
                    asset_id=name.lower(),
                    samples=samples,
                    unmeasured=unmeasured(kind, mapping) if args.declare_unmeasured else (),
                )
                found = channel_coverage(window)
                entry = coverage.setdefault(
                    f"{name}/{mapping}",
                    {
                        "measured": list(found.measured),
                        "diagnosable": [c.fault_code.value for c in found.diagnosable],
                        "not_diagnosable": {c.fault_code.value: c.reason for c in found.not_diagnosable},
                        "text": coverage_text(found),
                        "days": 0,
                        "days_with_other_coverage": 0,
                    },
                )
                entry["days"] += 1
                entry["days_with_other_coverage"] += entry["diagnosable"] != [
                    c.fault_code.value for c in found.diagnosable
                ]
                for method in ("threshold", "core6", "mvp12"):
                    outcome = run_method(method, window)
                    results.append(
                        {
                            "file": name,
                            "day": day,
                            "label": label,
                            "fault": description,
                            "family": family(description) if label else "unfaulted",
                            "mapping": mapping,
                            "method": method,
                            **outcome,
                        }
                    )
    scored = [r for r in results if "skipped" not in r]
    summary = {}
    for mapping in ("strict", "proxy"):
        for method in ("threshold", "core6", "mvp12"):
            subset = [r for r in scored if r["mapping"] == mapping and r["method"] == method]
            summary[f"{mapping}/{method}"] = {
                "all": score(subset),
                "by_file": {name: score([r for r in subset if r["file"] == name]) for name in FILES},
                "candidates": dict(Counter(c for r in subset for c in r["candidates"])),
                "quality_issues": dict(Counter(q for r in subset for q in r.get("quality_issues", []))),
                # Days per report observation code, e.g. PARTIAL_CLEAR (engine 0.11.0).
                "observation_days": dict(Counter(o for r in subset for o in set(r.get("observations", [])))),
            }
    args.output_dir.mkdir(parents=True)
    report = {
        "dataset": "LBNL AFDD evaluation data sets (OpenEI 910)",
        "doi": "10.25984/1824861",
        "license": "CC BY 4.0",
        "window_local": [str(WINDOW[0]), str(WINDOW[1])],
        "declare_unmeasured": args.declare_unmeasured,
        "sources": sources,
        "skipped": [r for r in results if "skipped" in r],
        "summary": summary,
        "channel_coverage": coverage,
        "setpoint_band_check": setpoint_band_check(args.raw_dir),
    }
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    with (args.output_dir / "days.csv").open("w", newline="") as stream:
        fields = [
            "file",
            "day",
            "label",
            "fault",
            "family",
            "mapping",
            "method",
            "status",
            "candidates",
            "observations",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in scored:
            writer.writerow(
                {
                    **row,
                    "candidates": " ".join(row["candidates"]),
                    "observations": " ".join(row.get("observations", [])),
                }
            )
    print(json.dumps({k: v["all"] for k, v in summary.items()}, indent=1))
    for key, entry in coverage.items():
        print(f"\n## {key} ({entry['days']} gün, farklı kapsamlı gün {entry['days_with_other_coverage']})")
        print(entry["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
