# CanovaTwin X

**A simulation-first digital twin for investigating data-center cooling faults.**

Application **0.27.0** · analysis engine **0.13.0** · research prototype ·
[MIT License](LICENSE)

## Purpose

CanovaTwin X turns cooling telemetry into a traceable fault report: what happened,
the likely cause, the evidence behind it and what an engineer should check first.
It lets you study cooling faults before any access to physical control equipment.

- Twelve deterministic specialist roles check data quality, analyse signals, rank
  candidate causes with a classifier trained on digital-twin data, criticise the
  candidates and verify every number against the raw measurements. The roles are rules
  plus that one classifier; no language model is involved. The critic only drops a
  candidate that has contradicting evidence; it did not drop or reorder a candidate in
  any of the 22 evaluation cases.
- Every analysis is stored in SQLite with an audit trail and can be replayed.
- A local React panel and API show incidents, evidence, charts and a printable report.
- There is no command path to equipment, no cloud service and no LLM call. No company
  telemetry or credentials are in this repository.

## Install

Python **3.12+** and [uv](https://docs.astral.sh/uv/). Node.js **22** only to develop
the panel.

```sh
uv sync --locked --extra dev --no-editable
```

Installation needs internet access once; everything else runs offline. For a regular
local server (`init`, read/write keys) see [usage](docs/USAGE.md) and [API](docs/API.md).

## Demo

```sh
.venv/bin/canovatwin-api demo
```

This creates a separate demo database under `.local/demo/`, records five synthetic
analyses on two virtual cooling units and opens the panel already signed in. The
five-minute walkthrough with measured screen values is [docs/demo.md](docs/demo.md).

## Results

All results come from **synthetic data** produced by the project's own digital twin.

| Measure | Result |
|---|---|
| Classifier, held-out synthetic test (4,000 windows) | 94.8% top-1, 99.7% top-2, 95.2% fault macro F1, 1.8% false alarms |
| End-to-end evaluation, 22 synthetic cases | 20/20 faults alarmed, candidate macro F1 1.00 (an upper bound: in distribution) |
| Fan loss vs fan command/feedback mismatch | about 81% separated from passive data; under hard conditions fan loss is mostly read as mismatch |
| Fan step test in the twin (30-point command drop for 60 s, 20 seeds, two conditions, two severities) | 160/160 separated by the proportional reading; noiseless twin, partly by construction, not tested in the field |
| Inlet sensor offset | 0.5 °C: 0/20 caught; 1 °C: 20/20 |
| Public building data (LBNL AFDD, 44 faulty days) | 0/44 diagnosed: the buildings measure 3–5 of the 11 channels, so only the two data-quality classes are diagnosable |

Details, denominators and how each number is reproduced:
[thesis conclusion](docs/THESIS_CONCLUSION.md), [evaluation](docs/EVALUATION.md),
[classifier](docs/LEARNING.md), [public data](docs/PUBLIC_DATA_LBNL_AFDD.md).

## Limits

- The classifier is trained only on simulation. Its accuracy on a real facility has
  never been measured; on public building data it produced no diagnosis.
- Fan loss and fan mismatch cannot be told apart reliably from passive measurements.
  The report says so and recommends a short fan step test, which separated them in the
  twin but has not been tried on a real fan.
- Model probabilities are not calibrated on field data, and no separate calibration
  step is applied. On the synthetic test split the expected calibration error is 0.005
  (10 bins); that holds only inside the twin. The panel shows High / Medium / Low
  confidence; the number sits in a folded detail marked "kalibre edilmedi".
- Sensor offsets below 1 °C are not detected (0.5 °C: 0/20; 1 °C: 20/20).
- Only the inlet temperature is checked for freezing: against the reference inlet
  sensor, or, without one, against the supply air or for a single value over the whole
  window (engine 0.12.0). With 1 °C sensors few freezes are caught (15 and 1 of 120).
  Other channels that freeze raise no warning.
- What-if results come from a reduced, uncalibrated thermal model.
- 24 of the 36 registered roles are planned, not implemented. Document search is
  keyword matching over local notes.
- The panel accepts one CSV file at a time (up to 1 MB, last 3–600 rows analysed)
  through the same validator as `canovatwin-dataset`. Unmapped channels count as not
  measured, and the channel coverage report says which fault classes are out of reach.
  Without all 11 channels no cause is diagnosed. An anomaly on the measured channels
  (a rise, a high or very low inlet, no return–supply difference) is reported as
  needing review without a cause. Otherwise the result is "no signs on measured
  channels (partial coverage)" and the incident closes automatically; that result needs
  a window of at least 60 s and 30 rows, at most 12 hours, and an inlet that is not
  frozen. Over 12 hours a short rise is lost in the rules' first and last thirds, so
  nothing found is not reported as calm.
- That calm partial-coverage result is not evidence of health. On public building data
  35 of 44 faulty days got it and were closed automatically: the controllers
  compensated, so the measured supply air stayed normal. In a four-channel file from
  the twin, cooling losses of severity 0.4 and below, communication loss and control
  oscillation got it in 20 of 20 windows.
- No physical device or PLC connection exists; it would be a separate, later stage.

Development and quality gate: [DEVELOPMENT.md](docs/DEVELOPMENT.md) ·
[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) ·
[CHANGELOG.md](CHANGELOG.md) · [project status](docs/PROJECT_STATUS.md)
