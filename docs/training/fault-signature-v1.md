# Fault-signature classifier — fault-signature-v1

Artifact SHA-256: `ac7a6039e609b19966a0e8599448178267817afeb39927f9d0cb5958bdbd76e7` · features: `signature-features-1.0`
Selected: 64 hidden units, L2=0.0001, epoch 1140 (validation log-loss 0.1284).
Decision thresholds (validation only): {'fault_threshold': 0.6, 'candidate_threshold': 0.8, 'report_threshold': 0.3}

Windows are digital-twin data with measurement augmentation. Thresholds and model
selection never saw the test split.

| Split | Windows | Top-1 | Top-2 | Macro F1 (fault set) | Exact fault set | Alarm recall | False alarms | ECE |
|---|---|---|---|---|---|---|---|---|
| train | 16000 | 96.64% | 99.94% | 96.61% | 93.23% | 99.66% | 1.54% | 0.0141 |
| validation | 4000 | 93.95% | 99.85% | 94.95% | 90.88% | 99.58% | 1.51% | 0.0098 |
| test | 4000 | 93.88% | 99.78% | 94.60% | 91.07% | 99.41% | 2.60% | 0.0155 |

## Test split per class

| Class | Support | Precision | Recall |
|---|---|---|---|
| normal | 462 | 96.15% | 97.19% |
| fan_loss | 438 | 76.50% | 75.80% |
| sensor_bias | 467 | 100.00% | 99.36% |
| load_surge | 449 | 96.26% | 97.55% |
| cooling_loss | 445 | 100.00% | 99.55% |
| airflow_restriction | 393 | 100.00% | 99.49% |
| fan_mismatch | 441 | 76.19% | 76.19% |
| control_oscillation | 469 | 100.00% | 100.00% |
| combined | 436 | 99.31% | 99.31% |

## Test confusion (rows: truth, columns: top-1)

| | normal | fan_loss | sensor_bias | load_surge | cooling_loss | airflow_restriction | fan_mismatch | control_oscillation | combined |
|---|---|---|---|---|---|---|---|---|---|
| normal | 449 | 0 | 0 | 13 | 0 | 0 | 0 | 0 | 0 |
| fan_loss | 0 | 332 | 0 | 1 | 0 | 0 | 104 | 0 | 1 |
| sensor_bias | 2 | 0 | 464 | 1 | 0 | 0 | 0 | 0 | 0 |
| load_surge | 11 | 0 | 0 | 438 | 0 | 0 | 0 | 0 | 0 |
| cooling_loss | 2 | 0 | 0 | 0 | 443 | 0 | 0 | 0 | 0 |
| airflow_restriction | 0 | 0 | 0 | 2 | 0 | 391 | 0 | 0 | 0 |
| fan_mismatch | 3 | 100 | 0 | 0 | 0 | 0 | 336 | 0 | 2 |
| control_oscillation | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 469 | 0 |
| combined | 0 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 433 |
