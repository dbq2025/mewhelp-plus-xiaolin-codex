from types import SimpleNamespace as NS

from scripts.cost_by_intent import _aggregate, _query


def test_untagged_generations_remain_visible_in_total():
    assert _aggregate([{"traceId": "resume", "tags": [], "sum_totalTokens": 15517}]) == [
        {"intent": "未归类", "tokens": 15517, "count": 1}]


def test_resume_metadata_provides_intent_without_event():
    generation = NS(id="r1", trace_id="resume", name="model", type="GENERATION",
                    tags=[], metadata={"intent": "退款退货"}, usage_details={"total": 35})
    client = NS(api=NS(observations=NS(get_many=lambda **kw: NS(data=[generation], meta=NS(cursor=None)))))
    assert _aggregate(_query(client, "2026-11-24T00:00:00Z", "2026-11-25T00:00:00Z")) == [
        {"intent": "退款退货", "tokens": 35, "count": 1}]


def test_v2_pages_join_intent_and_count_cached_generation_once():
    generation = NS(id="g1", trace_id="t1", name="model", type="GENERATION",
                    tags=[], metadata={}, usage_details={"input": 10, "input_cache_read": 20,
                                                        "output": 5, "total": 35})
    event = NS(id="e1", trace_id="t1", name="intent-tagged", type="EVENT",
               tags=[], metadata={"intent": "商品咨询"}, usage_details={})
    calls = []

    def get_many(**kwargs):
        calls.append(kwargs)
        if kwargs["cursor"] is None:
            return NS(data=[generation], meta=NS(cursor="next"))
        return NS(data=[generation, event], meta=NS(cursor=None))

    client = NS(api=NS(observations=NS(get_many=get_many)))
    rows = _query(client, "2026-11-22T00:00:00Z", "2026-11-23T00:00:00Z")
    assert _aggregate(rows) == [{"intent": "商品咨询", "tokens": 35, "count": 1}]
    assert len(calls) == 2
    assert calls[0]["from_start_time"].utcoffset().total_seconds() == 0
