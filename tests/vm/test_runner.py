#!/usr/bin/env python3
"""Orchestrator for VM integration test scenarios.

This script runs inside the VM (or on the host, driving tests via vagrant ssh).
It executes each scenario in sequence and produces a JSON report.
"""

import json
import sys
import time
from pathlib import Path

# Ensure the tests/vm directory is on the path
sys.path.insert(0, str(Path(__file__).parent))

from scenarios import test_01_launch, test_02_extension, test_03_full_cycle

REPORT_PATH = Path("/tmp/podium-test-report.json")

SCENARIOS = [
    test_01_launch,
    test_02_extension,
    test_03_full_cycle,
]


def main() -> int:
    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scenarios": [],
        "summary": {"total": 0, "passed": 0, "failed": 0},
    }

    for scenario in SCENARIOS:
        name = scenario.__name__.split(".")[-1]
        print(f"\n{'=' * 60}")
        print(f"Running: {name}")
        print(f"{'=' * 60}")

        try:
            result = scenario.run()
        except Exception as e:
            result = {
                "name": name,
                "steps": [{"name": "scenario execution", "passed": False, "detail": str(e)}],
                "passed": False,
            }

        report["scenarios"].append(result)
        report["summary"]["total"] += 1
        if result["passed"]:
            report["summary"]["passed"] += 1
            print(f"  PASSED ({len(result['steps'])} steps)")
        else:
            report["summary"]["failed"] += 1
            print("  FAILED")
            for step in result["steps"]:
                status = "OK" if step["passed"] else "FAIL"
                print(f"    [{status}] {step['name']}")
                if step.get("detail") and not step["passed"]:
                    print(f"           {step['detail'][:100]}")

    # Write report
    REPORT_PATH.write_text(json.dumps(report, indent=2))

    # Print summary
    s = report["summary"]
    print(f"\n{'=' * 60}")
    print(f"Results: {s['passed']}/{s['total']} scenarios passed")
    print(f"Report: {REPORT_PATH}")
    print(f"{'=' * 60}")

    return 0 if s["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
