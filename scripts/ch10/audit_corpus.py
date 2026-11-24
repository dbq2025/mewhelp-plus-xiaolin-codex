"""Recheck synthetic labels against taxonomy before freezing the dataset.

This is automated review, not human annotation or evidence of real-world accuracy.
"""
import asyncio
import hashlib
import json
from pathlib import Path

from pydantic import BaseModel

from app.core.llm import structured
from app.core.taxonomy import LABEL2ID, terminology_table

ROOT = Path("data/ch10")
CACHE = Path(".local-ml/label-audit")


class LabelResult(BaseModel):
    id: int
    labels: list[str]


class AuditedLabels(BaseModel):
    """Return one validated label set for every supplied question ID."""
    items: list[LabelResult]


async def main():
    source = ROOT / "corpus_labeled.jsonl"
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line]
    CACHE.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(4)
    model = structured(AuditedLabels, streaming=False, temperature=0)

    async def batch(start):
        items = [{"id": i, "text": rows[i]["text"]} for i in range(start, min(start + 20, len(rows)))]
        payload = json.dumps(items, ensure_ascii=False)
        key = hashlib.sha256(("v1" + payload).encode()).hexdigest()
        cached = CACHE / f"{key}.json"
        if cached.exists():
            result = AuditedLabels.model_validate_json(cached.read_text(encoding="utf-8"))
        else:
            async with sem:
                result = await model.ainvoke(
                    "你是电商问题标签复核员。只按实际提问诉求标注，不按背景提及词标注。"
                    "例：付款时能开发票吗只有发票；承重多少属于商品信息；"
                    "猫爬架尺寸放得下吗属于尺码；买大了想退为尺码+退换货。"
                    "其他不能随意附加到明确类目。保持所有ID完整且不重复。\n"
                    + terminology_table() + "\n待复核：" + payload
                    + "\n必须调用 AuditedLabels 工具返回每个ID的labels。")
        expected = {item["id"] for item in items}
        if len(result.items) != len(expected) or {item.id for item in result.items} != expected:
            raise ValueError("Audit response IDs do not match input")
        if any(not item.labels or any(lb not in LABEL2ID for lb in item.labels) for item in result.items):
            raise ValueError("Audit returned invalid labels")
        cached.write_text(result.model_dump_json(), encoding="utf-8")
        print(f"Audited {start + len(items)}/{len(rows)}", flush=True)
        return result.items

    results = await asyncio.gather(*(batch(start) for start in range(0, len(rows), 20)))
    changes = []
    for result in results:
        for item in result:
            labels = list(dict.fromkeys(item.labels))
            old = rows[item.id]["labels"]
            if set(old) != set(labels):
                changes.append({"text": rows[item.id]["text"], "before": old, "after": labels})
            rows[item.id]["labels"] = labels
    # Preserve the pre-review version; publish only after every batch is valid.
    (ROOT / "corpus_before_audit.jsonl").write_bytes(source.read_bytes())
    source.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8")
    report = {"reviewer": "LLM automated review", "human_reviewed": False,
              "reviewed": len(rows), "changed": len(changes), "changes": changes}
    (ROOT / "label_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Review complete: {len(rows)} rows, {len(changes)} changed", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
