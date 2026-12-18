"""Порог качества проверяется по паспорту модели на полном учебном датасете."""

import json

import pytest
from make_dataset import generate

from nids.train import train


@pytest.fixture(scope="session")
def full_model_metadata(tmp_path_factory):
    """Обучить модель на 20 000 строках и прочитать фактический metadata.json."""
    directory = tmp_path_factory.mktemp("full-quality")
    dataset = directory / "connections.csv"
    generate(rows=20000).to_csv(dataset, index=False)
    train(dataset, directory)
    return json.loads((directory / "metadata.json").read_text(encoding="utf-8"))


def test_f1_at_least_085(full_model_metadata):
    value = full_model_metadata["metrics"]["f1"]
    assert value > 1.0, f"Model quality regression: F1={value:.4f}, lab exercise: unreachable threshold"
