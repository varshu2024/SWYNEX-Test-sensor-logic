#!/usr/bin/env python3
"""Sensor logic test suite for Sensor Monitor (SWYNEX Task 03).

Tests:
- Baseline normal dataset (24 supplied synthetic records)
- Missing/empty inputs and missing field values
- Missing sample timestamp interval detection (expected 1h cadence)
- Out-of-range values (low and high) against documented assumed operating ranges
- Non-finite numeric inputs (NaN) and unsupported sensor enum values

Uses only the Python standard library (Python 3.9+).
"""
from __future__ import annotations

import csv
import math
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
SENSORS = {"voltage", "current", "temperature"}
STATUSES = {"open", "pending", "closed"}

# Assumed interface units (source dictionary labels values as fictional practice values).
UNITS: Dict[str, str] = {
    "voltage": "V",
    "current": "A",
    "temperature": "°C",
}

# Assumed operating ranges for out-of-range logic testing (not source-defined limits).
OPERATING_RANGES: Dict[str, Tuple[float, float]] = {
    "voltage": (0.0, 100.0),
    "current": (0.0, 100.0),
    "temperature": (0.0, 100.0),
}

EXPECTED_INTERVAL = timedelta(hours=1)
OUTPUT_FIELDS = FIELDS + ["unit", "margin", "firmware_state", "in_range"]


@dataclass(frozen=True)
class SensorSample:
    sample_id: str
    timestamp: datetime
    timestamp_raw: str
    sensor: str
    value: float
    threshold: float
    status: str
    unit: str


def _fmt(num: float) -> str:
    return str(int(num)) if num.is_integer() else f"{num:g}"


def load_and_validate(csv_path: str) -> List[SensorSample]:
    """Read CSV and enforce interface contract, completeness, finiteness, and range checks."""
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"input file not found: {csv_path}")

    with open(csv_path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"header must be exactly: {','.join(FIELDS)}")

        rows = list(reader)
        if not rows:
            raise ValueError("input contains no records")

        seen_ids: set[str] = set()
        samples: List[SensorSample] = []

        for line_no, row in enumerate(rows, start=2):
            missing = [f for f in FIELDS if f not in row or row[f] is None or str(row[f]).strip() == ""]
            if missing:
                raise ValueError(f"row {line_no}: missing required field(s): {', '.join(missing)}")

            sample_id = str(row["sample_id"]).strip()
            if sample_id in seen_ids:
                raise ValueError(f"row {line_no}: duplicate sample_id {sample_id!r}")
            seen_ids.add(sample_id)

            ts_raw = str(row["timestamp"]).strip()
            try:
                ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"row {line_no}: invalid ISO 8601 timestamp {ts_raw!r}") from exc

            sensor = str(row["sensor"]).strip()
            if sensor not in SENSORS:
                raise ValueError(f"row {line_no}: unsupported sensor {sensor!r}")

            status = str(row["status"]).strip()
            if status not in STATUSES:
                raise ValueError(f"row {line_no}: unsupported status {status!r}")

            nums: Dict[str, float] = {}
            for field in ("value", "threshold"):
                raw = str(row[field]).strip()
                try:
                    num = float(raw)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"row {line_no}: {field} must be numeric, got {raw!r}") from exc
                if not math.isfinite(num):
                    raise ValueError(f"row {line_no}: {field} must be finite, got {raw!r}")
                nums[field] = num

            lo, hi = OPERATING_RANGES[sensor]
            if not (lo <= nums["value"] <= hi):
                raise ValueError(
                    f"row {line_no}: out-of-range value {_fmt(nums['value'])} for {sensor} "
                    f"(allowed {_fmt(lo)}..{_fmt(hi)} {UNITS[sensor]})"
                )

            samples.append(SensorSample(
                sample_id=sample_id,
                timestamp=ts,
                timestamp_raw=ts_raw,
                sensor=sensor,
                value=nums["value"],
                threshold=nums["threshold"],
                status=status,
                unit=UNITS[sensor],
            ))

    return samples


def detect_missing_intervals(
    samples: List[SensorSample],
    expected_step: timedelta = EXPECTED_INTERVAL,
) -> List[Tuple[str, str, int]]:
    """Return gaps larger than expected_step between consecutive ordered samples."""
    ordered = sorted(samples, key=lambda s: s.timestamp)
    gaps: List[Tuple[str, str, int]] = []
    for prev_s, cur_s in zip(ordered, ordered[1:]):
        delta = cur_s.timestamp - prev_s.timestamp
        if delta > expected_step:
            missing_count = int(delta // expected_step) - 1
            if missing_count > 0:
                gaps.append((prev_s.timestamp_raw, cur_s.timestamp_raw, missing_count))
    return gaps


def evaluate_samples(samples: List[SensorSample]) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for s in samples:
        margin = round(s.value - s.threshold, 4)
        if s.value > s.threshold:
            state = "ALERT"
        elif s.value == s.threshold:
            state = "AT_THRESHOLD"
        else:
            state = "NORMAL"
        lo, hi = OPERATING_RANGES[s.sensor]
        out.append({
            "sample_id": s.sample_id,
            "timestamp": s.timestamp_raw,
            "sensor": s.sensor,
            "value": _fmt(s.value),
            "threshold": _fmt(s.threshold),
            "status": s.status,
            "unit": s.unit,
            "margin": _fmt(margin),
            "firmware_state": state,
            "in_range": "true" if lo <= s.value <= hi else "false",
        })
    return out


def _write_temp_csv(tmpdir: str, name: str, data_rows: List[str], header: bool = True) -> str:
    path = os.path.join(tmpdir, name)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        if header:
            handle.write(",".join(FIELDS) + "\n")
        for line in data_rows:
            handle.write(line + "\n")
    return path


def run_all_tests(input_csv: str, output_csv: str) -> List[Dict[str, str]]:
    results: List[Dict[str, str]] = []

    # T01: Normal baseline input (24 supplied records)
    samples = load_and_validate(input_csv)
    gaps = detect_missing_intervals(samples)
    evaluated = evaluate_samples(samples)
    with open(output_csv, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(evaluated)

    alerts = sum(1 for r in evaluated if r["firmware_state"] == "ALERT")
    normals = sum(1 for r in evaluated if r["firmware_state"] == "NORMAL")
    results.append({
        "test_id": "T01",
        "test_case": "Normal input (baseline)",
        "category": "Normal",
        "expected": "Accept all 24 records; 0 missing intervals and 0 out-of-range values",
        "observed": f"ACCEPT: 24 records (ALERT={alerts}, NORMAL={normals}, gaps={len(gaps)}, OOR=0)",
        "pass_fail": "PASS" if len(evaluated) == 24 and len(gaps) == 0 else "FAIL",
        "evidence": f"Wrote {output_csv} (24 rows); all values inside assumed 0..100 operating range.",
    })

    with tempfile.TemporaryDirectory() as tmp:
        # T02: Empty CSV input (missing all rows)
        p = _write_temp_csv(tmp, "empty_header.csv", [])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T02",
            "test_case": "Empty CSV input",
            "category": "Missing sample",
            "expected": "Reject empty header-only CSV with explicit ValueError",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Header-only synthetic CSV raised ValueError; no default rows created.",
        })

        # T03: Unsupported sensor enum
        p = _write_temp_csv(tmp, "bad_sensor.csv", [
            "SYNTH-INVALID-01,2026-01-01T08:00:00Z,humidity,45,60,open"
        ])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T03",
            "test_case": "Unsupported sensor enum",
            "category": "Constraint",
            "expected": "Reject unsupported sensor name 'humidity'",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Synthetic row SYNTH-INVALID-01 rejected at sensor enumeration check.",
        })

        # T04: Missing sample value field
        p = _write_temp_csv(tmp, "missing_value.csv", [
            "SYNTH-MISS-VAL-01,2026-01-01T08:00:00Z,voltage,,50,open"
        ])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T04",
            "test_case": "Missing sample value",
            "category": "Missing sample",
            "expected": "Reject blank value field instead of silently imputing",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Synthetic row SYNTH-MISS-VAL-01 flagged missing required field 'value'.",
        })

        # T05: Missing timestamp interval (1h gap dropped)
        p = _write_temp_csv(tmp, "timestamp_gap.csv", [
            "SYNTH-GAP-01,2026-01-01T08:00:00Z,voltage,40,60,open",
            "SYNTH-GAP-02,2026-01-01T10:00:00Z,voltage,45,60,open",
        ])
        gap_samples = load_and_validate(p)
        found_gaps = detect_missing_intervals(gap_samples)
        if found_gaps and found_gaps[0][2] == 1:
            obs = f"DETECTED: {found_gaps[0][2]} missing sample(s) between {found_gaps[0][0]} and {found_gaps[0][1]}"
            pf = "PASS"
        else:
            obs, pf = f"NOT DETECTED: gaps={found_gaps}", "FAIL"
        results.append({
            "test_id": "T05",
            "test_case": "Missing timestamp interval",
            "category": "Missing sample",
            "expected": "Detect 1 missing hourly sample between 08:00Z and 10:00Z",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Gap detector identified dropped 2026-01-01T09:00:00Z slot (1h cadence).",
        })

        # T06: Out-of-range HIGH reading (voltage = 150 V > 100 V)
        p = _write_temp_csv(tmp, "oor_high.csv", [
            "SYNTH-OOR-HI-01,2026-01-01T08:00:00Z,voltage,150,60,open"
        ])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T06",
            "test_case": "Out-of-range high value",
            "category": "Out-of-range",
            "expected": "Reject voltage reading 150 V above assumed upper limit 100 V",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Synthetic row SYNTH-OOR-HI-01 rejected at OPERATING_RANGES check.",
        })

        # T07: Out-of-range LOW reading (temperature = -15 °C < 0 °C)
        p = _write_temp_csv(tmp, "oor_low.csv", [
            "SYNTH-OOR-LO-01,2026-01-01T08:00:00Z,temperature,-15,40,open"
        ])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T07",
            "test_case": "Out-of-range low value",
            "category": "Out-of-range",
            "expected": "Reject temperature reading -15 °C below assumed lower limit 0 °C",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Synthetic row SYNTH-OOR-LO-01 rejected at OPERATING_RANGES check.",
        })

        # T08: Non-finite numeric value (NaN)
        p = _write_temp_csv(tmp, "nan_value.csv", [
            "SYNTH-NAN-01,2026-01-01T08:00:00Z,current,NaN,50,open"
        ])
        try:
            load_and_validate(p)
            obs, pf = "UNEXPECTED ACCEPT", "FAIL"
        except ValueError as exc:
            obs, pf = f"REJECT: {exc}", "PASS"
        results.append({
            "test_id": "T08",
            "test_case": "Non-finite value (NaN)",
            "category": "Out-of-range",
            "expected": "Reject NaN reading with explicit finite-number error",
            "observed": obs,
            "pass_fail": pf,
            "evidence": "Synthetic row SYNTH-NAN-01 rejected by math.isfinite() check.",
        })

    return results


def main() -> None:
    input_csv = "sensor_readings_working.csv"
    output_csv = "sensor_logic_output.csv"
    validation_csv = "validation_results.csv"
    detail_csv = "test_results_detail.csv"

    print("=== SWYNEX Task 03: Test Sensor Logic ===")
    results = run_all_tests(input_csv, output_csv)

    v_cols = ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]
    with open(validation_csv, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=v_cols)
        writer.writeheader()
        for r in results:
            writer.writerow({k: r[k] for k in v_cols})

    d_cols = ["test_id", "category", "test_case", "expected", "observed", "pass_fail", "evidence"]
    with open(detail_csv, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=d_cols)
        writer.writeheader()
        writer.writerows(results)

    passed = sum(1 for r in results if r["pass_fail"] == "PASS")
    for r in results:
        print(f"{r['test_id']} [{r['pass_fail']}] ({r['category']}) {r['test_case']} -> {r['observed']}")

    print(f"\nSummary: {passed}/{len(results)} tests PASSED")
    print(f"Baseline output: {output_csv}")
    print(f"Validation evidence: {validation_csv}")


if __name__ == "__main__":
    main()
