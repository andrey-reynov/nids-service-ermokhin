"""Проверить реальный HTTP /predict без установки клиентских зависимостей."""

from __future__ import annotations

import argparse
import json
from urllib.request import Request, urlopen


def main() -> None:
    """Послать валидное соединение и проверить контракт ответа контейнера."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    connection = {
        "protocol_type": "tcp",
        "service": "http",
        "flag": "SF",
        "duration": 3.5,
        "src_bytes": 491,
        "dst_bytes": 2032,
        "count": 4,
        "srv_count": 3,
        "serror_rate": 0,
        "rerror_rate": 0,
        "same_srv_rate": 0.95,
        "diff_srv_rate": 0.05,
        "dst_host_count": 31,
        "dst_host_srv_count": 29,
    }
    request = Request(
        args.url.rstrip("/") + "/predict",
        data=json.dumps(connection).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        result = json.load(response)
        if response.status != 200 or result.get("prediction") not in {"normal", "attack"}:
            raise SystemExit(f"Invalid prediction response: {result}")
        if not isinstance(result.get("model_version"), str) or not 0 <= result["probability"] <= 1:
            raise SystemExit(f"Invalid prediction contract: {result}")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
