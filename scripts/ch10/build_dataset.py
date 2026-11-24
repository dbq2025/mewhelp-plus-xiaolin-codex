# 来源：公众号@小林coding
# 后端八股网站：xiaolincoding.com
# Agent网站：xiaolinnote.com
# 简历模版：jianli.xiaolinnote.com
"""ch10 数据集:分层划分 80/10/10 + 训练集增强(同义词替换/句式微调)。
增强只扩训练集——验证/测试是考题,不许照练习题变。运行:make ch10-dataset(需聊天上游)。"""
import asyncio
import json
import pathlib
import argparse

from app.core.llm import get_chat_model
from app.core.taxonomy import TOPIC_NAMES
from scripts.ch10.corpus_lib import canonical_text, dedupe_for_split, split_dataset

SRC = pathlib.Path("data/ch10/corpus_labeled.jsonl")
OUT = pathlib.Path("data/ch10/dataset")
# 第一版评估翻车的定向补数:光杆「买大了想退」类短句(无商品名/无「尺码」字眼)
# 训练覆盖不足,尺码打不出来;只补训练集,考题不动
SUPPLEMENT = pathlib.Path(__file__).parent / "supplement_sizefit.jsonl"

AUGMENT_PROMPT = """把下面这句电商客服用户问题改写一个变体:换同义词、微调句式(比如改成「我想问一下……」的口气),
不改原意、不增删诉求。只输出改写后的句子。

{text}"""


async def augment(samples: list[dict], concurrency: int = 8) -> list[dict]:
    model = get_chat_model()
    sem = asyncio.Semaphore(concurrency)

    async def one(s: dict) -> dict | None:
        async with sem:
            try:
                r = await model.ainvoke(AUGMENT_PROMPT.format(text=s["text"]))
                t = r.content.strip()
            except Exception as e:
                print(f"[augment] 改写失败,丢弃该变体: {s['text'][:30]}… ({type(e).__name__})")
                return None
        return {"text": t, "labels": s["labels"], "origin": "augmented"} if t else None

    outs = await asyncio.gather(*[one(s) for s in samples])
    return [o for o in outs if o]


def _dump(path: pathlib.Path, samples: list[dict]) -> None:
    path.write_text("\n".join(
        json.dumps(s, ensure_ascii=False)
        for s in samples), encoding="utf-8")


def _dist(name: str, samples: list[dict]) -> None:
    counts = {n: 0 for n in TOPIC_NAMES}
    for s in samples:
        for lb in s["labels"]:
            counts[lb] += 1
    print(f"{name}({len(samples)} 条): " + " ".join(f"{k}={v}" for k, v in counts.items()))


async def main(no_augment: bool = False) -> None:
    samples = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    overrides_path = pathlib.Path(__file__).parent / "label_overrides.jsonl"
    if overrides_path.exists():
        overrides = {canonical_text(item["text"]): item["labels"] for item in
                     (json.loads(line) for line in overrides_path.read_text(encoding="utf-8").splitlines() if line.strip())}
        samples = [{**s, "labels": overrides.get(canonical_text(s["text"]), s["labels"])} for s in samples]
    samples = dedupe_for_split(samples)
    train, val, test = split_dataset(samples)
    aug = [] if no_augment else await augment(train)
    seen = {canonical_text(s["text"]) for s in samples}
    for a in aug:
        key = canonical_text(a["text"])
        if key and key not in seen:
            train.append(a)
            seen.add(key)
    if SUPPLEMENT.exists():                       # 定向补数只进训练集
        sup = [json.loads(l) for l in SUPPLEMENT.read_text(encoding="utf-8").splitlines()
               if l.strip()]
        for s in sup:
            key = canonical_text(s["text"])
            if key and key not in seen:
                train.append({**s, "origin": "supplement"})
                seen.add(key)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, ds in (("train", train), ("val", val), ("test", test)):
        _dump(OUT / f"{name}.jsonl", ds)
        _dist(name, ds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-augment", action="store_true", help="先训练不增强的可复现基线，避免额外API调用")
    args = parser.parse_args()
    asyncio.run(main(no_augment=args.no_augment))
