import pytest
from langchain_core.runnables import RunnableLambda
from langchain_core.utils.function_calling import convert_to_openai_tool
from app.core import intent


@pytest.mark.asyncio
async def test_refund_uses_unescaped_public_tool_name(monkeypatch):
    def structured(schema, **kwargs):
        assert convert_to_openai_tool(schema)['function']['name'] == 'IntentClassification'
        assert kwargs['temperature'] == 0
        return RunnableLambda(lambda _: schema(intent='退款退货', confidence=0.95))
    monkeypatch.setattr(intent.llm, 'structured', structured)
    assert await intent.classify('我想退款，买错了，订单号忘记了，请先让我选择订单。') == {
        'intent': '退款退货', 'confidence': 0.95}
