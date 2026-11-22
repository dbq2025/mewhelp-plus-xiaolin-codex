# 来源：公众号@小林coding
# 后端八股网站：xiaolincoding.com
# Agent网站：xiaolinnote.com
# 简历模版：jianli.xiaolinnote.com
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda

from app.api import extract as extract_api
from app.main import app
from app.schemas.extract import AfterSalesTicket


def test_extractor_uses_function_calling_without_dependency_override(monkeypatch):
    """Exercise the real chain: the upstream rejects the default json_schema mode."""
    ticket = AfterSalesTicket(
        order_id="1001", request_type="退款", expected_solution="商品损坏申请退款"
    )

    class ToolCallingModel:
        def with_structured_output(self, schema, *, method):
            assert schema is AfterSalesTicket
            assert method == "function_calling"
            return RunnableLambda(lambda _: ticket)

    monkeypatch.setattr("app.core.llm.get_chat_model", lambda **_: ToolCallingModel())
    response = TestClient(app).post(
        "/api/extract", json={"text": "演示订单1001商品损坏申请退款"}
    )
    assert response.status_code == 200
    assert response.json()["order_id"] == "1001"
    assert response.json()["request_type"] == "退款"


def override(runnable):
    app.dependency_overrides[extract_api.get_extractor] = lambda: runnable
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_extract_returns_structured_json():
    ticket = AfterSalesTicket(
        order_id="MH20260701123", request_type="退款", expected_solution="到货损坏要求退款"
    )
    client = override(RunnableLambda(lambda _: ticket))
    resp = client.post("/api/extract", json={"text": "订单 MH20260701123 散架了,退款"})
    assert resp.status_code == 200
    assert resp.json() == {
        "order_id": "MH20260701123",
        "request_type": "退款",
        "expected_solution": "到货损坏要求退款",
    }


def test_extract_upstream_failure_returns_502():
    def boom(_):
        raise RuntimeError("upstream down")

    client = override(RunnableLambda(boom))
    resp = client.post("/api/extract", json={"text": "随便说点什么"})
    assert resp.status_code == 502
    assert "detail" in resp.json()


def test_extract_validates_empty_text():
    client = override(RunnableLambda(lambda _: None))
    assert client.post("/api/extract", json={"text": ""}).status_code == 422
