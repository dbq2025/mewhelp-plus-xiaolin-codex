from types import SimpleNamespace

import pytest

from scripts.ch10 import build_corpus


@pytest.mark.asyncio
async def test_simulation_does_not_invent_missing_target_label(monkeypatch):
    class Stub:
        async def ainvoke(self, prompt):
            return SimpleNamespace(items=[SimpleNamespace(text="快递在哪", labels=["物流"])])
    monkeypatch.setattr(build_corpus, "structured", lambda *a, **k: Stub())
    with pytest.raises(RuntimeError, match="造数不足"):
        await build_corpus.simulate("退换货", 1)


@pytest.mark.asyncio
async def test_simulation_keeps_valid_multilabel(monkeypatch):
    class Stub:
        async def ainvoke(self, prompt):
            return SimpleNamespace(items=[SimpleNamespace(
                text="买大了想退", labels=["尺码", "退换货", "尺码"])])
    monkeypatch.setattr(build_corpus, "structured", lambda *a, **k: Stub())
    result = await build_corpus.simulate("退换货", 1)
    assert result == [{"text": "买大了想退", "labels": ["尺码", "退换货"], "origin": "simulated"}]
