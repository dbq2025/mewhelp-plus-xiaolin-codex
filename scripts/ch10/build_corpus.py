# 来源：公众号@小林coding
# 后端八股网站：xiaolincoding.com
# Agent网站：xiaolinnote.com
# 简历模版：jianli.xiaolinnote.com
"""ch10 语料流水线:捞池 → 脱敏去重 → LLM 修错别字 → LLM 预标 → 模拟补足 → 导出人工抽审。
运行:make ch10-corpus(需 mysql + 聊天上游)。产物落 data/ch10/,抽审文件给用户对话里审。"""
import asyncio
import json
import pathlib
import random
import argparse

from pydantic import BaseModel

from app.core.llm import get_chat_model, structured
from app.core.taxonomy import LABEL2ID, TOPIC_CLASSES, terminology_table
from app.db import repository
from scripts.ch10.corpus_lib import dedupe, desensitize
from scripts.ch10.prelabel import prelabel_batch

OUT = pathlib.Path("data/ch10")
TARGET_PER_CLASS = 200
SIM_BATCH = 20     # 单次造数条数,小批多次控质量

CLEAN_PROMPT = """修正下面这句用户问题里的错别字和乱格式:不改语义、不改口语风格、不增删诉求,
没有错误就原样返回。只输出句子本身。

{text}"""


class _SimItem(BaseModel):
    text: str
    labels: list[str]


class SimulatedQuestions(BaseModel):
    """Return generated course demo questions and their topic labels."""
    items: list[_SimItem]


SIMULATE_PROMPT = """你是电商客服语料造数员。为猫用品电商「喵喵优选」(卖猫粮、冻干、猫零食、猫砂盆、\
猫抓板、猫窝、猫爬架、猫碗、逗猫棒、项圈等)生成 {n} 条模拟用户问题,全部命中主题类目「{name}」。

17 类权威术语表:
{terminology}

要求:
1. 每条一句独立、语义完整的口语化用户问题,长短语气多样,贴近真实客服提问,彼此不重复。
2. 大约 15% 用方言土话(如「俺买的那玩意儿咋还没到俺这疙瘩」),10% 故意带错别字(如「退活」=退货),\
15% 是多诉求句——除「{name}」外再字面提到一个其他类目的诉求,labels 把两个类都打上。
3. 其余条目只含「{name}」一个诉求,labels 只有它。
4. 标签铁律:字面提到几个诉求打几个标签,一个不多一个不少;标签取术语表类目名原文。"""


def _dump(path: pathlib.Path, samples: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in samples),
                    encoding="utf-8")


async def clean_texts(texts: list[str], concurrency: int = 8) -> list[str]:
    model = get_chat_model()
    sem = asyncio.Semaphore(concurrency)

    async def one(t: str) -> str:
        async with sem:
            try:
                r = await model.ainvoke(CLEAN_PROMPT.format(text=t))
                out = r.content.strip()
                return out or t
            except Exception as e:
                print(f"[clean] 调用失败,原样保留: {t[:30]}… ({type(e).__name__})")
                return t

    return list(await asyncio.gather(*[one(t) for t in texts]))


async def simulate(name: str, need: int) -> list[dict]:
    model = structured(SimulatedQuestions, streaming=False)
    out: list[dict] = []
    misses = 0
    while len(out) < need and misses < 5:
        n = min(SIM_BATCH, need - len(out))
        try:
            r: SimulatedQuestions = await model.ainvoke(SIMULATE_PROMPT.format(
                n=n, name=name, terminology=terminology_table())
                + "\n必须调用 SimulatedQuestions 工具返回 items。")
        except Exception as e:
            print(f"[simulate] {name} 一批失败({type(e).__name__}),重试(misses={misses + 1})")
            misses += 1
            continue
        got = 0
        for it in r.items:
            if not it.labels or name not in it.labels or any(lb not in LABEL2ID for lb in it.labels):
                continue  # 拒收错误标签，不擅自补标签掩盖造数失败
            labels = list(dict.fromkeys(it.labels))
            if it.text.strip():
                out.append({"text": it.text.strip(), "labels": labels, "origin": "simulated"})
                got += 1
        misses = misses + 1 if got == 0 else 0
    if len(out) < need:
        raise RuntimeError(f"{name} 造数不足：需要 {need} 条，仅获得 {len(out)} 条")
    return out[:need]


async def main(demo: bool = False, target_per_class: int = TARGET_PER_CLASS) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # 1) 捞池(标准化问法优先)
    pool = [] if demo else await repository.list_pool_texts()
    raw = [{"text": p["text"], "labels": [], "origin": "pool"} for p in pool]
    _dump(OUT / "corpus_raw.jsonl", raw)
    print(f"捞池 {len(raw)} 条")
    # 2) 清洗:脱敏 → 去重 → LLM 修错别字 → 再去重
    cleaned = dedupe([{**s, "text": desensitize(s["text"])} for s in raw])
    fixed = await clean_texts([s["text"] for s in cleaned])
    cleaned = dedupe([{**s, "text": t} for s, t in zip(cleaned, fixed)])
    _dump(OUT / "corpus_clean.jsonl", cleaned)
    print(f"清洗后 {len(cleaned)} 条")
    # 3) 预标真实问题
    labels = await prelabel_batch([s["text"] for s in cleaned])
    labeled = [{**s, "labels": lb} for s, lb in zip(cleaned, labels)]
    # 4) 模拟补足:按标签计数补到每类 TARGET_PER_CLASS(多诉求句给命中的每类都记数)
    counts = {c.name: 0 for c in TOPIC_CLASSES}
    for s in labeled:
        for lb in s["labels"]:
            counts[lb] += 1
    sem = asyncio.Semaphore(4)

    async def generate(c):
        need = target_per_class - counts[c.name]
        if need <= 0:
            return []
        cache = OUT / f"simulated_{LABEL2ID[c.name]}.jsonl"
        if cache.exists():
            cached = [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines() if line]
            if len(cached) >= need and all(c.name in s["labels"] for s in cached):
                return cached[:need]
        async with sem:
            sims = await simulate(c.name, need)
            _dump(cache, sims)
            print(f"{c.name}: 已生成并保存 {len(sims)} 条", flush=True)
            return sims

    batches = await asyncio.gather(*(generate(c) for c in TOPIC_CLASSES))
    for sims in batches:
        labeled.extend(sims)
        for s in sims:
            for lb in s["labels"]:
                counts[lb] += 1
    labeled = dedupe(labeled)
    counts = {c.name: sum(c.name in s["labels"] for s in labeled) for c in TOPIC_CLASSES}
    _dump(OUT / "corpus_labeled.jsonl", labeled)
    (OUT / "corpus_manifest.json").write_text(json.dumps({
        "source": "course_demo_synthetic" if demo else "pool_and_synthetic",
        "human_reviewed": False,
        "target_per_class": target_per_class,
        "total": len(labeled),
        "note": "模拟数据仅用于课程训练验证，不代表真实业务泛化效果",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"语料总量 {len(labeled)} 条;各类:{counts}")
    # 5) 抽审导出:真实池全量 + 每类模拟抽 5
    rng = random.Random(42)
    lines = ["# ch10 语料人工抽审(预标 + 模拟)", "",
             "> 格式:问题 → 标签。看到错标直接指出原句。", "",
             "## 真实池问题(全量)", ""]
    for s in labeled:
        if s["origin"] == "pool":
            lines.append(f"- {s['text']} → {'、'.join(s['labels'])}")
    lines += ["", "## 模拟问题(每类抽 5)", ""]
    for c in TOPIC_CLASSES:
        sims = [s for s in labeled if s["origin"] == "simulated" and c.name in s["labels"]]
        lines.append(f"### {c.name}")
        lines += [f"- {s['text']} → {'、'.join(s['labels'])}"
                  for s in rng.sample(sims, min(5, len(sims)))]
        lines.append("")
    (OUT / "sample_review.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"抽审文件已导出:{OUT / 'sample_review.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="仅课程模拟数据，不访问正式问题池")
    parser.add_argument("--target-per-class", type=int, default=TARGET_PER_CLASS)
    args = parser.parse_args()
    if args.target_per_class < 1:
        parser.error("--target-per-class must be positive")
    asyncio.run(main(demo=args.demo, target_per_class=args.target_per_class))
