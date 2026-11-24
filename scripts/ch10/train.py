# 来源：公众号@小林coding
# 后端八股网站：xiaolincoding.com
# Agent网站：xiaolinnote.com
# 简历模版：jianli.xiaolinnote.com
"""ch10 训练:RoBERTa-wwm-ext 全参微调,17 类多标签(BCEWithLogitsLoss)。
运行:make ch10-train。设备自适应 cuda→mps→cpu(Trainer 自动挑);正则化 weight_decay + 早停盯验证集 micro-F1。
HF 下载不通时:HF_ENDPOINT=https://hf-mirror.com make ch10-train。"""
import json
import pathlib
import hashlib
import importlib.metadata

import numpy as np
from sklearn.metrics import f1_score
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          Trainer, TrainerCallback,
                          TrainingArguments, default_data_collator)

from app.core.taxonomy import ID2LABEL, LABEL2ID, NUM_CLASSES
from scripts.ch10.inference_lib import apply_threshold

BASE = "hfl/chinese-roberta-wwm-ext"
DATA = pathlib.Path("data/ch10/dataset")
OUT = pathlib.Path("data/ch10/model")


def load_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def encode(samples: list[dict], tokenizer) -> list[dict]:
    enc = tokenizer([s["text"] for s in samples], truncation=True,
                    padding="max_length", max_length=128)
    items = []
    for i, s in enumerate(samples):
        vec = [0.0] * NUM_CLASSES                 # float 向量:BCEWithLogitsLoss 要求
        for lb in s["labels"]:
            vec[LABEL2ID[lb]] = 1.0
        items.append({"input_ids": enc["input_ids"][i],
                      "attention_mask": enc["attention_mask"][i],
                      "token_type_ids": enc["token_type_ids"][i],
                      "labels": vec})
    return items


def compute_metrics(eval_pred):
    logits, labels = eval_pred
    preds = apply_threshold(1 / (1 + np.exp(-logits)), 0.5)
    return {"micro_f1": f1_score(labels, preds, average="micro", zero_division=0),
            "macro_f1": f1_score(labels, preds, average="macro", zero_division=0)}


class BestInMemory(TrainerCallback):
    """自行维护最佳权重和连续两轮无提升的早停，不依赖磁盘 checkpoint 状态。"""

    def __init__(self, model):
        self.model = model
        self.best_metric = -1.0
        self.best_state = None
        self.bad_epochs = 0

    def on_evaluate(self, args, state, control, metrics=None, **kwargs):
        score = (metrics or {}).get("eval_micro_f1", -1.0)
        if score > self.best_metric:
            self.bad_epochs = 0
            self.best_metric = score
            self.best_state = {k: v.detach().to("cpu", copy=True)
                               for k, v in self.model.state_dict().items()}
        else:
            self.bad_epochs += 1
            if self.bad_epochs >= 2:
                control.should_training_stop = True


def main() -> None:
    local_base = pathlib.Path("data/ch10/base_model")
    source = str(local_base) if (local_base / "download_manifest.json").exists() else BASE
    tokenizer = AutoTokenizer.from_pretrained(source)
    model = AutoModelForSequenceClassification.from_pretrained(
        source, num_labels=NUM_CLASSES, problem_type="multi_label_classification",
        id2label=ID2LABEL, label2id=LABEL2ID)
    train_ds = encode(load_jsonl(DATA / "train.jsonl"), tokenizer)
    val_ds = encode(load_jsonl(DATA / "val.jsonl"), tokenizer)
    args = TrainingArguments(
        output_dir="data/ch10/checkpoints",       # 只放训练日志,save_strategy=no 不写权重
        eval_strategy="epoch",                    # v5 参数名,不是 evaluation_strategy
        save_strategy="no",                       # 零磁盘 checkpoint,最优权重走 BestInMemory
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=64,
        num_train_epochs=8,
        weight_decay=0.01,                        # 正则化防过拟合
        metric_for_best_model="micro_f1",         # EarlyStopping 盯它
        greater_is_better=True,
        logging_steps=20,
        seed=42,
        data_seed=42,
        report_to="none",
    )
    best_cb = BestInMemory(model)
    trainer = Trainer(
        model=model, args=args,
        train_dataset=train_ds, eval_dataset=val_ds,
        processing_class=tokenizer,               # v5:tokenizer= 已改名
        data_collator=default_data_collator,
        compute_metrics=compute_metrics,
        callbacks=[best_cb],
    )
    trainer.train()
    if best_cb.best_state is not None:            # 回填验证集最优权重(替代 load_best_model_at_end)
        model.load_state_dict(best_cb.best_state)
        print(f"回填最优权重:验证集 micro-F1 {best_cb.best_metric:.4f}")
    # 验证集上扫全局最优阈值(0.30~0.70 步进 0.05)
    logits = trainer.predict(val_ds).predictions
    probs = 1 / (1 + np.exp(-logits))
    gold = np.array([d["labels"] for d in val_ds])
    best_t, best_f1 = 0.5, -1.0
    for t in np.arange(0.30, 0.71, 0.05):
        f1 = f1_score(gold, apply_threshold(probs, float(t)), average="micro", zero_division=0)
        if f1 > best_f1:
            best_t, best_f1 = round(float(t), 2), float(f1)
    OUT.mkdir(parents=True, exist_ok=True)
    trainer.save_model(OUT)
    tokenizer.save_pretrained(OUT)
    trainer.state.save_to_json(str(OUT / "trainer_state.json"))
    (OUT / "training_manifest.json").write_text(json.dumps({
        "base_model": BASE,
        "base_download": json.loads((local_base / "download_manifest.json").read_text(encoding="utf-8"))
                         if (local_base / "download_manifest.json").exists() else None,
        "base_revision": getattr(model.config, "_commit_hash", None),
        "seed": 42,
        "versions": {p: importlib.metadata.version(p) for p in ("torch", "transformers", "accelerate")},
        "dataset_sha256": {name: hashlib.sha256((DATA / f"{name}.jsonl").read_bytes()).hexdigest()
                           for name in ("train", "val")},
        "train_size": len(train_ds), "val_size": len(val_ds),
        "best_val_micro_f1": best_cb.best_metric,
        "threshold_policy": "sigmoid_then_threshold_with_argmax_fallback",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "threshold.json").write_text(
        json.dumps({"threshold": best_t, "val_micro_f1": best_f1}))
    print(f"最优阈值 {best_t},验证集 micro-F1 {best_f1:.4f};模型已存 {OUT}")


if __name__ == "__main__":
    main()
