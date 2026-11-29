import allure
import jsonschema
import pytest

from tests.schemas import BOOKING_ID_LIST_SCHEMA, BOOKING_SCHEMA

pytestmark = allure.feature("查询")


@allure.story("过滤查询数据隔离")
@allure.severity(allure.severity_level.BLOCKER)
@pytest.mark.smoke
def test_list_filter_returns_only_own_record(api, booking):
    """用唯一 lastname 做隔离：过滤结果必须精确等于自己这条。

    断言用 == 而不是 in —— in 无法发现"过滤参数被忽略、返回全库"的情况。
    """
    uniq = booking["payload"]["lastname"]
    r = api.get("/booking", params={"lastname": uniq})
    assert r.status_code == 200

    body = r.json()
    jsonschema.validate(body, BOOKING_ID_LIST_SCHEMA)

    ids = [item["bookingid"] for item in body]
    assert ids == [booking["id"]], f"唯一 lastname {uniq!r} 命中异常: {ids}"


@allure.story("全量列表包含自身")
@allure.severity(allure.severity_level.NORMAL)
def test_list_all_is_non_empty(api, booking):
    """全量列表至少包含自己刚建的那条（证明写入对列表可见）。"""
    ids = [item["bookingid"] for item in api.get("/booking").json()]
    assert booking["id"] in ids


@allure.story("详情回查字段一致")
@allure.severity(allure.severity_level.NORMAL)
def test_get_detail_matches_payload(api, booking):
    r = api.get(f"/booking/{booking['id']}")
    assert r.status_code == 200
    jsonschema.validate(r.json(), BOOKING_SCHEMA)
    assert r.json()["lastname"] == booking["payload"]["lastname"]


@allure.story("不存在 id 返回 404")
@allure.severity(allure.severity_level.NORMAL)
def test_get_missing_id_returns_404(api):
    assert api.get("/booking/99999999").status_code == 404
