"""Freeze dataset hashes and verify normalized overlap and label coverage."""
import hashlib
import json
from pathlib import Path

from app.core.taxonomy import LABEL2ID, SEVERITY
from scripts.ch10.corpus_lib import canonical_text


def main():
    root = Path("data/ch10")
    manifest_path = root / "corpus_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    report = {"source": manifest.get("source", "unknown"), "human_reviewed": manifest.get("human_reviewed", False),
              "limitations": "自动生成及自动复核；归一化重复检查不等于语义改写泄漏审计；不代表真实业务表现",
              "splits": {}, "overlap": {}}
    keys = {}
    for name in ("train", "val", "test"):
        path = root / "dataset" / f"{name}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        if not rows or any(not s["labels"] or any(lb not in LABEL2ID for lb in s["labels"]) for s in rows):
            raise ValueError(f"Invalid split: {name}")
        keys[name] = {canonical_text(row["text"]) for row in rows}
        if len(keys[name]) != len(rows):
            raise ValueError(f"Duplicate normalized text in {name}")
        counts = {lb: sum(lb in s["labels"] for s in rows) for lb in LABEL2ID}
        report["splits"][name] = {"size": len(rows), "support": counts,
                                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        report["overlap"][f"{a}_{b}"] = len(keys[a] & keys[b])
    report["passed"] = (not any(report["overlap"].values())
                        and all(all(split["support"].values()) for split in report["splits"].values())
                        and all(report["splits"]["test"]["support"][lb] >= 20
                                for lb in LABEL2ID if SEVERITY[lb] == "严"))
    (root / "reports" / "dataset_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit("Dataset failed validation")


if __name__ == "__main__":
    main()
