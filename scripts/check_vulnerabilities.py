"""Вывести сводку Trivy и запретить публикацию при HIGH/CRITICAL."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def main() -> None:
    """Прочитать JSON-отчёт; завершиться с кодом 1 при высоких уязвимостях."""
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/check_vulnerabilities.py report.json")
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if not isinstance(report, dict) or report.get("SchemaVersion") != 2:
        raise SystemExit("Invalid Trivy report: expected SchemaVersion 2")
    results = report.get("Results")
    if not isinstance(results, list) or not results:
        raise SystemExit("Invalid Trivy report: Results must be a non-empty list")
    levels = {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
    for result in results:
        if not isinstance(result, dict) or not isinstance(result.get("Target"), str):
            raise SystemExit("Invalid Trivy result: missing Target")
        vulnerabilities = result.get("Vulnerabilities") or []
        if not isinstance(vulnerabilities, list) or any(
            not isinstance(item, dict) or item.get("Severity") not in levels
            for item in vulnerabilities
        ):
            raise SystemExit("Invalid Trivy vulnerability severity")
    counts = Counter(
        item["Severity"]
        for result in results
        for item in result.get("Vulnerabilities", []) or []
    )
    for level in ["UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"]:
        print(f"{level}: {counts[level]}")
    if counts["HIGH"] or counts["CRITICAL"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
