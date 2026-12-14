"""اختبارات معايرة الثقة (بلا شبكة وبلا قاعدة بيانات)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import calibration, config  # noqa: E402


def test_bucket_accuracy_groups_confs():
    pairs = [(0.95, True), (0.95, True), (0.65, False), (0.85, True), (0.85, False)]
    buckets = calibration.bucket_accuracy(pairs)
    assert buckets["0.9-1.0"] == {"n": 2, "accuracy": 1.0}
    assert buckets["0.8-0.9"] == {"n": 2, "accuracy": 0.5}
    assert buckets["0.6-0.7"] == {"n": 1, "accuracy": 0.0}
    assert buckets["0.0-0.5"]["accuracy"] is None


def test_recommend_threshold_picks_first_acceptable_bucket():
    pairs = (
        [(0.95, True)] * 10
        + [(0.75, True)] * 4
        + [(0.75, False)] * 6
        + [(0.55, False)] * 5
    )
    # فوق 0.8 الدقة 100%، وفوق 0.7 الدقة 70% فقط.
    assert calibration.recommend_threshold(pairs) == 0.8


def test_recommend_threshold_needs_samples():
    assert calibration.recommend_threshold([(0.9, True)]) is None


def test_threshold_reads_calibration_file(tmp_path, monkeypatch):
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"threshold": 0.55}), encoding="utf-8")
    monkeypatch.setattr(config, "CALIBRATION_PATH", str(path))
    assert calibration.threshold(0.7) == 0.55


def test_threshold_falls_back_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CALIBRATION_PATH", str(tmp_path / "missing.json"))
    assert calibration.threshold(0.7) == 0.7


def test_threshold_ignores_corrupt_file(tmp_path, monkeypatch):
    path = tmp_path / "calibration.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(config, "CALIBRATION_PATH", str(path))
    assert calibration.threshold(0.7) == 0.7
