from types import SimpleNamespace

import pytest

from scripts.ch10 import prelabel


@pytest.mark.asyncio
@pytest.mark.parametrize("labels", [[], ["不存在的类目"]])
async def test_invalid_labels_stop_pipeline(monkeypatch, labels):
    class Stub:
        async def ainvoke(self, prompt):
            return SimpleNamespace(labels=labels)
    monkeypatch.setattr(prelabel, "structured", lambda *a, **k: Stub())
    with pytest.raises(ValueError):
        await prelabel.prelabel_one("退货")


@pytest.mark.asyncio
async def test_upstream_error_is_not_other_label(monkeypatch):
    class Stub:
        async def ainvoke(self, prompt):
            raise ConnectionError("upstream unavailable")
    monkeypatch.setattr(prelabel, "structured", lambda *a, **k: Stub())
    with pytest.raises(RuntimeError) as exc:
        await prelabel.prelabel_one("快递在哪")
    assert isinstance(exc.value.__cause__, ConnectionError)


@pytest.mark.asyncio
async def test_multilabel_preserved_and_deduplicated(monkeypatch):
    class Stub:
        async def ainvoke(self, prompt):
            return SimpleNamespace(labels=["尺码", "退换货", "尺码"])
    monkeypatch.setattr(prelabel, "structured", lambda *a, **k: Stub())
    assert await prelabel.prelabel_one("买大了想退") == ["尺码", "退换货"]
