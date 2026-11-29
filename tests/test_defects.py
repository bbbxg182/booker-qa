"""已确认缺陷固化用例。

每一条都先用 probe_baseline.py / probe_baseline2.py 在基线上实测确认过，
不是"照着教程猜的"。strict=True 的语义：上游一旦修复，这些用例会变红，
提醒你更新缺陷表——而不是静默通过。

标记 defect 的用例在变异测试时用 -m "not defect" 排除：
xfail 本来就预期失败，跑进变异测试只会稀释捕获率。
"""

import pytest

from tests.factories import make_payload

pytestmark = pytest.mark.defect


def _collect(api, created_ids, payload):
    """POST 一条，若意外创建成功则登记 id 供 teardown 清理。"""
    r = api.post("/booking", json=payload)
    if r.status_code == 200:
        created_ids.append(r.json()["bookingid"])
    return r


# ---------------------------------------------------------------------------
# DEF-001  日期区间无校验：checkin 晚于 checkout 仍创建成功
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-001 日期区间无校验：checkin 晚于 checkout 仍返回 200",
)
def test_def001_checkin_after_checkout_should_be_rejected(api, created_ids):
    payload = make_payload(
        bookingdates={"checkin": "2026-12-10", "checkout": "2026-12-01"}
    )
    r = _collect(api, created_ids, payload)
    assert r.status_code == 400, f"期望 400 参数错误，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-002  非法日期格式被静默转成 "0NaN-aN-aN" 并落库
#          这是实测中最严重的一条：脏数据能进存储且可被查询命中
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-002 非法日期格式未校验，被转成 0NaN-aN-aN 落库",
)
def test_def002_malformed_date_should_be_rejected(api, created_ids):
    payload = make_payload(
        bookingdates={"checkin": "not-a-date", "checkout": "2026-12-03"}
    )
    r = _collect(api, created_ids, payload)
    assert r.status_code == 400, (
        f"期望 400 拒绝非法日期，实际 {r.status_code}，"
        f"回显={r.json().get('booking', {}).get('bookingdates') if r.status_code == 200 else '-'}"
    )


# ---------------------------------------------------------------------------
# DEF-003  totalprice 接受负数
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-003 totalprice 接受负数，无取值校验",
)
def test_def003_negative_totalprice_should_be_rejected(api, created_ids):
    r = _collect(api, created_ids, make_payload(totalprice=-1))
    assert r.status_code == 400, f"期望 400，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-004  totalprice 类型错误被静默转成 null
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-004 totalprice 传字符串 'abc' 被静默转为 null 并创建成功",
)
def test_def004_string_totalprice_should_be_rejected(api, created_ids):
    r = _collect(api, created_ids, make_payload(totalprice="abc"))
    # _collect 已在 status==200 时登记过 id，这里不再重复登记
    if r.status_code == 200:
        assert r.json()["booking"]["totalprice"] is None, "假设是转 null，实际不是，需复核"
    assert r.status_code == 400, f"期望 400 类型错误，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-005  firstname 无长度上限（5000 字符通过）
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-005 firstname 无长度上限，5000 字符仍创建成功",
)
def test_def005_overlong_firstname_should_be_rejected(api, created_ids):
    r = _collect(api, created_ids, make_payload(firstname="A" * 5000))
    assert r.status_code == 400, f"期望 400，实际 {r.status_code}"


# ---------------------------------------------------------------------------
# DEF-006  缺失必填字段返回 500 而非 400
#          REST 语义错误：客户端输入问题不该是服务端内部错误
# ---------------------------------------------------------------------------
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
    r = _collect(api, created_ids, payload)
    assert r.status_code == 400, (
        f"缺 {missing} 时期望 400 参数错误，实际 {r.status_code}"
    )


# ---------------------------------------------------------------------------
# DEF-007  鉴权失败返回 200 + reason，而非 401
# ---------------------------------------------------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="DEF-007 错误凭据返回 200 {reason: Bad credentials}，语义应为 401",
)
def test_def007_bad_credentials_should_return_401(api):
    r = api.post("/auth", json={"username": "admin", "password": "wrong"})
    assert r.status_code == 401, f"期望 401，实际 {r.status_code} {r.text}"


# ---------------------------------------------------------------------------
# DEF-008  对不存在资源的 PUT/PATCH/DELETE 返回 405 而非 404
#          405 是"该资源不支持此方法"，404 是"资源不存在"，语义混淆
# ---------------------------------------------------------------------------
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
    assert r.status_code == 404, (
        f"{method} 不存在的资源期望 404，实际 {r.status_code} {r.text}"
    )
