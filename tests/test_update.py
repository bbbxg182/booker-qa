import pytest

from tests.factories import KEY_FIELDS, make_payload


def test_put_without_auth_is_rejected(api, booking):
    r = api.put(f"/booking/{booking['id']}", json=make_payload())
    assert r.status_code in (401, 403), f"无鉴权 PUT 未被拒绝: {r.status_code}"


def test_put_updates_all_fields(api, booking, auth_headers):
    """PUT 全量替换。逐字段断言，不用整字典相等。

    整字典相等会因 additionalneeds 缺省为 null、服务端补默认字段而假红。
    """
    new = make_payload(firstname="Updated", totalprice=999)
    r = api.put(f"/booking/{booking['id']}", json=new, headers=auth_headers)
    assert r.status_code == 200

    fetched = api.get(f"/booking/{booking['id']}").json()
    for field in KEY_FIELDS:
        assert fetched[field] == new[field], (
            f"PUT 后字段 {field} 未生效: fetched={fetched.get(field)!r} sent={new.get(field)!r}"
        )


def test_patch_partial_update(api, booking, auth_headers):
    """PATCH 只改指定字段，其余保持原值。"""
    original = dict(booking["payload"])
    r = api.patch(
        f"/booking/{booking['id']}",
        json={"firstname": "Patched"},
        headers=auth_headers,
    )
    assert r.status_code == 200

    fetched = api.get(f"/booking/{booking['id']}").json()
    assert fetched["firstname"] == "Patched"
    assert fetched["lastname"] == original["lastname"], "PATCH 不应改动未指定字段"
