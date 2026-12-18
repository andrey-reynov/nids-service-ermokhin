"""Отправить воспроизводимую выборку CSV на /predict и проверить успешность ответов."""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

import httpx

from nids.schemas import Connection


def main() -> None:
    """Прочитать CSV, выбрать строки с seed и отправить заданное число запросов."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/connections.csv"))
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    with args.data.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        parser.error("dataset is empty")
    rng = random.Random(args.seed)
    with httpx.Client(base_url=args.url, timeout=15) as client:
        for _ in range(args.count):
            payload = Connection.model_validate(rng.choice(rows)).model_dump()
            response = client.post("/predict", json=payload)
            response.raise_for_status()
    print(f"Successful predictions: {args.count}")


if __name__ == "__main__":
    main()
