#!/usr/bin/env python3
"""Orchestrator for VM integration test scenarios.

Runs each scenario in sequence and produces a JSON report.
Scenarios are organized in tiers:
  T1 (01-05): Headless — CLI + D-Bus, no GNOME session needed
  T2 (06):    Dashboard UI — needs GNOME session + xdotool
  T3 (07):    Extension — needs full GNOME Shell
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from scenarios import (
    test_01_launch,
    test_02_extension,
    test_03_full_cycle,
    test_04_containers,
    test_05_errors,
    test_06_dashboard_ui,
    test_07_extension,
)

REPORT_PATH = Path("/tmp/podium-test-report.json")

TIER1_SCENARIOS = [
    test_01_launch,  # T1.1: CLI lifecycle
    test_02_extension,  # T1.2: Import/export
    test_05_errors,  # T1.6: Error handling
]

TIER1_CONTAINER_SCENARIOS = [
    test_04_containers,  # T1.5: Container lifecycle (needs Podman)
]

TIER2_SCENARIOS = [
    test_03_full_cycle,  # T1.3+T1.4: D-Bus coherence (needs dashboard/display)
    test_06_dashboard_ui,  # T2.1+T2.2: Dashboard UI
]

TIER3_SCENARIOS = [
    test_07_extension,  # T3.1: Extension
]


def run_scenarios(scenarios: list, report: dict) -> None:
    for scenario in scenarios:
        name = scenario.__name__.split(".")[-1]
        print(f"\n{'=' * 60}")
        print(f"  {name}")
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
            for s in result["steps"]:
                status = "OK" if s["passed"] else "FAIL"
                print(f"    [{status}] {s['name']}")
                if s.get("detail") and not s["passed"]:
                    print(f"           {s['detail'][:120]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Podium VM integration tests")
    parser.add_argument(
        "--tier",
        type=int,
        choices=[1, 2, 3],
        default=None,
        help="Run only a specific tier (1=headless, 2=dashboard UI, 3=extension)",
    )
    parser.add_argument(
        "--skip-containers",
        action="store_true",
        help="Skip container lifecycle tests (T1.5) if Podman unavailable",
    )
    args = parser.parse_args()

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scenarios": [],
        "summary": {"total": 0, "passed": 0, "failed": 0},
    }

    if args.tier is None or args.tier == 1:
        print("\n>>> TIER 1: Headless Tests (CLI + D-Bus)")
        run_scenarios(TIER1_SCENARIOS, report)
        if not args.skip_containers:
            run_scenarios(TIER1_CONTAINER_SCENARIOS, report)

    if args.tier is None or args.tier == 2:
        print("\n>>> TIER 2: Dashboard UI Tests")
        run_scenarios(TIER2_SCENARIOS, report)

    if args.tier is None or args.tier == 3:
        print("\n>>> TIER 3: Extension Tests")
        run_scenarios(TIER3_SCENARIOS, report)

    # Write report
    REPORT_PATH.write_text(json.dumps(report, indent=2))

    # Summary
    s = report["summary"]
    print(f"\n{'=' * 60}")
    print(f"  Results: {s['passed']}/{s['total']} scenarios passed")
    if s["failed"] > 0:
        print(f"  FAILED: {s['failed']} scenario(s)")
    print(f"  Report: {REPORT_PATH}")
    print(f"{'=' * 60}")

    return 0 if s["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
