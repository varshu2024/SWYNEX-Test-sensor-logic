# README — Simulated Sensor Monitor (Task 03: Test Sensor Logic)

## Overview
This project tests **missing samples**, **out-of-range values**, **non-finite numbers**, and **constraint violations** against the simulated sensor monitor baseline (`practice-data.csv`). It uses only the Python standard library — no external packages, real sensors, or credentials are required.

## Deliverables
- `test_sensor_logic.py` — reproducible test harness validating baseline readings, missing samples, timestamp gaps, out-of-range readings, `NaN`, and invalid enums.
- `original_input_snapshot.csv` — preserved copy of supplied `practice-data.csv`.
- `sensor_readings_working.csv` — separate working copy of the 24 supplied practice records.
- `sensor_logic_output.csv` — evaluated baseline output (6 original fields + `unit`, `margin`, `firmware_state`, `in_range`).
- `validation_results.csv` — 8 test cases recorded using supplied `validation-template.csv` columns (`T01`–`T08`).
- `test_results_detail.csv` — detailed test table including test category.
- `test_run.txt` — captured terminal output from running `test_sensor_logic.py`.

## Setup & How to Run
- **Requirements:** Python 3.9+ (standard library only; no `pandas` or `pip install` needed).
- Run from this folder:
  ```bash
  python test_sensor_logic.py
  ```

## Original-to-Output Workflow
1. Preserve supplied `practice-data.csv` untouched and snapshot to `original_input_snapshot.csv`.
2. Copy `practice-data.csv` to `sensor_readings_working.csv` as the working baseline.
3. Run `test_sensor_logic.py` to:
   - Validate and evaluate all 24 baseline records into `sensor_logic_output.csv`.
   - Execute synthetic test cases for empty CSV (`T02`), unsupported sensor (`T03`), missing `value` field (`T04`), missing 1-hour timestamp slot (`T05`), out-of-range high/low values (`T06`, `T07`), and `NaN` (`T08`).
   - Record expected vs. observed results and evidence in `validation_results.csv`.

## Assumptions, Decisions & Limitations
- **Assumed units:** `voltage` = `V`, `current` = `A`, `temperature` = `°C` (source dictionary leaves units unspecified).
- **Assumed operating ranges (for out-of-range testing):** `0..100` for each sensor (`V`, `A`, `°C`). These are explicit simulation assumptions — the supplied brief defines no physical device limits. All 24 supplied records fall inside `[0, 100]`.
- **Assumed sampling cadence:** 1 hour (`timedelta(hours=1)`), matching the supplied timestamps (`2026-01-01T08:00:00Z` through `2026-01-02T07:00:00Z`).
- **Fail-loud handling:** Missing inputs, blank fields, `NaN`, invalid enums, and out-of-range values raise explicit `ValueError` exceptions instead of silently imputing defaults.
- **Limitations:** Simulated software test suite only (no real ADC/hardware noise, calibration, or hysteresis). Batch validation stops at the first invalid row per file. All baseline and synthetic fault rows (`SYNTH-*`) are fictional.

## Screenshots & Output Visuals

### 1. Live Test Suite Terminal Output (`python test_sensor_logic.py`)
![Test Suite Terminal Run](screenshots/01_test_suite_terminal.png)

### 2. Full Validation Matrix (`validation_results.csv` — T01 to T08)
![Validation Matrix](screenshots/02_validation_matrix.png)

### 3. Missing Samples & Out-of-Range Spotlight
![Missing Samples and Out-of-Range Testing](screenshots/03_missing_samples_and_oor.png)

### 4. Baseline Sensor Ranges vs. Assumed Operating Band
![Baseline Sensor Ranges](screenshots/04_baseline_sensor_ranges.png)

### 5. Test Pipeline, Assumptions & Limitations
![Test Pipeline and Notes](screenshots/05_test_pipeline_and_notes.png)

### 6. Evaluated Baseline Output Table (`sensor_logic_output.csv`)
![Baseline Output Table](screenshots/06_baseline_output_table.png)
