import json
import hashlib

from app.api import acceptance


def test_historical_export_is_not_pass_when_model_is_missing(monkeypatch, tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "export_report.json").write_text(json.dumps({"passed": True}))
    monkeypatch.setattr(acceptance, "REPORTS", reports)
    monkeypatch.setattr(acceptance, "ONNX", tmp_path / "missing-onnx")
    result = acceptance._load_report("export_report.json", "ch10-export")
    assert result["present"] is False
    assert result["make"] == "ch10-export"


def test_current_golden_report_does_not_require_model(monkeypatch, tmp_path):
    (tmp_path / "golden_report.json").write_text(json.dumps({"passed": True}))
    monkeypatch.setattr(acceptance, "REPORTS", tmp_path)
    result = acceptance._load_report("golden_report.json", "ch10-golden")
    assert result["present"] is True and result["passed"] is True


def test_report_bound_to_different_weights_is_not_current(monkeypatch, tmp_path):
    model = tmp_path / "model"
    data = tmp_path / "dataset"
    model.mkdir()
    data.mkdir()
    (model / "model.safetensors").write_bytes(b"new weights")
    test_data = data / "test.jsonl"
    test_data.write_text('{}')
    report = {"model_sha256": hashlib.sha256(b"old weights").hexdigest(),
              "test_sha256": hashlib.sha256(test_data.read_bytes()).hexdigest()}
    (tmp_path / "eval_report.json").write_text(json.dumps(report))
    monkeypatch.setattr(acceptance, "REPORTS", tmp_path)
    monkeypatch.setattr(acceptance, "MODEL", model)
    monkeypatch.setattr(acceptance, "DATASET", data)
    assert acceptance._load_report("eval_report.json", "ch10-eval")["present"] is False
    report["model_sha256"] = hashlib.sha256(b"new weights").hexdigest()
    (tmp_path / "eval_report.json").write_text(json.dumps(report))
    assert acceptance._load_report("eval_report.json", "ch10-eval")["present"] is True
