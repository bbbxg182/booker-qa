"""已确认缺陷固化用例。

每一条都先用 probe_baseline.py / probe_baseline2.py 在基线上实测确认过，
不是"照着教程猜的"。strict=True 的语义：上游一旦修复，这些用例会变红，
提醒你更新缺陷表——而不是静默通过。

标记 defect 的用例在变异测试时用 -m "not defect" 排除：
xfail 本来就预期失败，跑进变异测试只会稀释捕获率。

报告可读性：每条用例都用 allure 挂上实际请求/响应与期望行为。
xfail 用例在 Allure 里显示为 skipped，若只靠断言消息，报告上看不到
服务端到底返回了什么——附件才是缺陷证据。
"""

import allure
import pytest

from tests.allure_helpers import attach_exchange, attach_expectation
from tests.factories import make_payload

pytestmark = [pytest.mark.defect, allure.feature("服务端行为缺陷")]


def _collect(api, created_ids, payload):
    """POST 一条，若意外创建成功则登记 id 供 teardown 清理。"""
    r = api.post("/booking", json=payload)
    if r.status_code == 200:
        created_ids.append(r.json()["bookingid"])
    return r


def _probe(api, created_ids, payload, expectation):
    """发请求并记录交互，返回响应。"""
    r = _collect(api, created_ids, payload)
    attach_exchange("POST", "/booking", payload, r)
    attach_expectation(expectation)
    return r


# ---------------------------------------------------------------------------
# DEF-001  日期区间无校验：checkin 晚于 checkout 仍创建成功
# ---------------------------------------------------------------------------
@allure.story("DEF-001 日期区间未校验")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-001 日期区间无校验：checkin 晚于 checkout 仍返回 200",
)
def test_def001_checkin_after_checkout_should_be_rejected(api, created_ids):
    payload = make_payload(
        bookingdates={"checkin": "2026-12-10", "checkout": "2026-12-01"}
    )
    r = _probe(
        api,
        created_ids,
        payload,
        "checkin(2026-12-10) 晚于 checkout(2026-12-01)，"
        "期望 400 参数错误；实际 200 并创建成功，下游按区间统计入住天数会得到负数。",
    )
    assert r.status_code == 400, f"期望 400 参数错误，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-002  非法日期格式被静默转成 "0NaN-aN-aN" 并落库
#          这是实测中最严重的一条：脏数据能进存储且可被查询命中
# ---------------------------------------------------------------------------
@allure.story("DEF-002 非法日期格式静默落库")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-002 非法日期格式未校验，被转成 0NaN-aN-aN 落库",
)
def test_def002_malformed_date_should_be_rejected(api, created_ids):
    payload = make_payload(
        bookingdates={"checkin": "not-a-date", "checkout": "2026-12-03"}
    )
    r = _probe(
        api,
        created_ids,
        payload,
        "checkin='not-a-date' 无法解析，期望 400 拒绝。"
        "实际 200，且 date-and-time 把它转成 '0NaN-aN-aN' 落库——"
        "脏数据会进存储、能被过滤查询命中，污染正常业务查询。",
    )
    detail = ""
    if r.status_code == 200:
        detail = f"，回显={r.json().get('booking', {}).get('bookingdates')}"
    assert r.status_code == 400, f"期望 400 拒绝非法日期，实际 {r.status_code}{detail}"


# ---------------------------------------------------------------------------
# DEF-003  totalprice 接受负数
# ---------------------------------------------------------------------------
@allure.story("DEF-003 金额接受负数")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-003 totalprice 接受负数，无取值校验",
)
def test_def003_negative_totalprice_should_be_rejected(api, created_ids):
    r = _probe(
        api,
        created_ids,
        make_payload(totalprice=-1),
        "totalprice=-1 期望 400；实际 200，负数金额被接受。",
    )
    assert r.status_code == 400, f"期望 400，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-004  totalprice 类型错误被静默转成 null
# ---------------------------------------------------------------------------
@allure.story("DEF-004 类型错误静默转 null")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-004 totalprice 传字符串 'abc' 被静默转为 null 并创建成功",
)
def test_def004_string_totalprice_should_be_rejected(api, created_ids):
    r = _probe(
        api,
        created_ids,
        make_payload(totalprice="abc"),
        "totalprice='abc' 类型错误，期望 400。"
        "实际 200，且被静默转成 null——调用方拿到 null 做算术会得到 NaN。",
    )
    # _collect 已在 status==200 时登记过 id，这里不再重复登记
    if r.status_code == 200:
        assert r.json()["booking"]["totalprice"] is None, "假设是转 null，实际不是，需复核"
    assert r.status_code == 400, f"期望 400 类型错误，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-005  firstname 无长度上限（5000 字符通过）
# ---------------------------------------------------------------------------
@allure.story("DEF-005 字段无长度上限")
@allure.severity(allure.severity_level.MINOR)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-005 firstname 无长度上限，5000 字符仍创建成功",
)
def test_def005_overlong_firstname_should_be_rejected(api, created_ids):
    payload = make_payload(firstname="A" * 5000)
    r = _probe(
        api,
        created_ids,
        payload,
        "firstname 长度 5000 字符，期望 400。实际 200，无任何长度约束，"
        "超大字段会撑大存储并可能影响列表接口响应体积。",
    )
    assert r.status_code == 400, f"期望 400，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-006  缺失必填字段返回 500 而非 400
#          REST 语义错误：客户端输入问题不该是服务端内部错误
# ---------------------------------------------------------------------------
@allure.story("DEF-006 缺必填字段返回 500")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-006 缺失必填字段返回 500 Internal Server Error 而非 400",
)
@pytest.mark.parametrize(
    "missing",
    ["firstname", "lastname", "totalprice", "depositpaid", "bookingdates"],
)
def test_def006_missing_required_field_should_be_400(api, created_ids, missing):
    payload = make_payload()
    payload.pop(missing)
    r = _probe(
        api,
        created_ids,
        payload,
        f"缺少必填字段 {missing}，期望 400 参数错误。"
        "实际 500 Internal Server Error——客户端输入错误被上报成服务端故障，"
        "生产环境会让 5xx 告警失真。",
    )
    assert r.status_code == 400, (
        f"缺 {missing} 时期望 400 参数错误，实际 {r.status_code}"
    )


# ---------------------------------------------------------------------------
# DEF-007  鉴权失败返回 200 + reason，而非 401
# ---------------------------------------------------------------------------
@allure.story("DEF-007 鉴权失败返回 200")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-007 错误凭据返回 200 {reason: Bad credentials}，语义应为 401",
)
def test_def007_bad_credentials_should_return_401(api):
    payload = {"username": "admin", "password": "wrong"}
    r = api.post("/auth", json=payload)
    attach_exchange("POST", "/auth", payload, r)
    attach_expectation(
        "错误密码期望 401 Unauthorized。实际 200 + {reason: Bad credentials}——"
        "调用方若只判断 HTTP 状态码，会把失败当成功。"
    )
    assert r.status_code == 401, f"期望 401，实际 {r.status_code} {r.text}"


# ---------------------------------------------------------------------------
# DEF-008  对不存在资源的 PUT/PATCH/DELETE 返回 405 而非 404
#          405 是"该资源不支持此方法"，404 是"资源不存在"，语义混淆
# ---------------------------------------------------------------------------
@allure.story("DEF-008 不存在资源返回 405")
@allure.severity(allure.severity_level.MINOR)
@pytest.mark.xfail(
    strict=True,
    reason="DEF-008 对不存在的 booking 做 PUT/PATCH/DELETE 返回 405 而非 404",
)
@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_def008_missing_resource_should_be_404(api, auth_headers, method):
    kwargs = {"headers": auth_headers}
    if method in ("PUT", "PATCH"):
        kwargs["json"] = make_payload()
    r = api.request(method, "/booking/99999999", **kwargs)
    attach_exchange(method, "/booking/99999999", kwargs.get("json"), r)
    attach_expectation(
        f"{method} /booking/99999999（不存在）期望 404 Not Found。"
        "实际 405 Method Not Allowed——405 的语义是'该资源不支持此方法'，"
        "与实际原因（资源不存在）不符，会误导客户端排错方向。"
    )
    assert r.status_code == 404, (
        f"{method} 不存在的资源期望 404，实际 {r.status_code} {r.text}"
    )
