# Fault-signature classifier — fault-signature-v2

Artifact SHA-256: `41fac0f021df5706d9add13e9eef1daa5ee58a42da8eb7594604d3429c2fb30c` · features: `signature-features-1.0`
Selected: 32 hidden units, L2=0.0001, epoch 1840 (validation log-loss 0.1063).
Decision thresholds (validation only): {'fault_threshold': 0.8, 'candidate_threshold': 0.8, 'report_threshold': 0.4}

Windows are digital-twin data with measurement augmentation. Thresholds and model
selection never saw the test split.

| Split | Windows | Top-1 | Top-2 | Macro F1 (fault set) | Exact fault set | Alarm recall | False alarms | ECE |
|---|---|---|---|---|---|---|---|---|
| train | 16000 | 96.52% | 99.93% | 96.67% | 94.89% | 99.27% | 0.50% | 0.0106 |
| validation | 4000 | 95.25% | 99.83% | 95.67% | 94.03% | 99.01% | 0.45% | 0.0062 |
| test | 4000 | 94.83% | 99.67% | 95.20% | 93.30% | 99.04% | 1.76% | 0.0048 |

## Test split per class

| Class | Support | Precision | Recall |
|---|---|---|---|
| normal | 454 | 96.46% | 96.04% |
| fan_loss | 441 | 81.18% | 81.18% |
| sensor_bias | 402 | 99.75% | 99.75% |
| load_surge | 436 | 95.93% | 97.25% |
| cooling_loss | 469 | 99.36% | 98.93% |
| airflow_restriction | 471 | 100.00% | 99.79% |
| fan_mismatch | 426 | 80.33% | 80.52% |
| control_oscillation | 465 | 100.00% | 100.00% |
| combined | 436 | 99.54% | 99.08% |

## Test confusion (rows: truth, columns: top-1)

| | normal | fan_loss | sensor_bias | load_surge | cooling_loss | airflow_restriction | fan_mismatch | control_oscillation | combined |
|---|---|---|---|---|---|---|---|---|---|
| normal | 436 | 0 | 1 | 16 | 1 | 0 | 0 | 0 | 0 |
| fan_loss | 0 | 358 | 0 | 1 | 0 | 0 | 82 | 0 | 0 |
| sensor_bias | 1 | 0 | 401 | 0 | 0 | 0 | 0 | 0 | 0 |
| load_surge | 10 | 0 | 0 | 424 | 2 | 0 | 0 | 0 | 0 |
| cooling_loss | 4 | 0 | 0 | 0 | 464 | 0 | 0 | 0 | 1 |
| airflow_restriction | 0 | 0 | 0 | 1 | 0 | 470 | 0 | 0 | 0 |
| fan_mismatch | 1 | 81 | 0 | 0 | 0 | 0 | 343 | 0 | 1 |
| control_oscillation | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 465 | 0 |
| combined | 0 | 2 | 0 | 0 | 0 | 0 | 2 | 0 | 432 |
