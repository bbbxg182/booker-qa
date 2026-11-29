import os

import httpx
import pytest

from tests.factories import make_payload  # noqa: F401  (供用例侧引用)

BASE_URL = os.getenv("BOOKER_URL", "http://127.0.0.1:3001")


@pytest.fixture(scope="session")
def api():
    """会话级 client。启动即验 SUT 就绪，避免把"服务没起来"误判成用例失败。"""
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        r = client.get("/ping")
        assert r.status_code == 201, f"SUT 未就绪: GET /ping -> {r.status_code}"
        yield client


@pytest.fixture(scope="session")
def token(api):
    """restful-booker 只有一个固定管理员账号，没有用户体系，无 create_user 概念。"""
    r = api.post("/auth", json={"username": "admin", "password": "password123"})
    assert r.status_code == 200 and "token" in r.json(), f"取 token 失败: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session")
def auth_headers(token):
    return {"Cookie": f"token={token}"}


@pytest.fixture
def booking(api, auth_headers):
    """用例级自建自删。

    用例只拿自己这条记录的 id 做断言，绝不引用固定 id。
    teardown 不信任 DELETE 的状态码，用详情接口 404 回查确认清理真的生效。
    """
    payload = make_payload()
    r = api.post("/booking", json=payload)
    assert r.status_code == 200, f"创建 booking 失败: {r.status_code} {r.text}"

    body = r.json()
    record = {"id": body["bookingid"], "payload": payload, "echo": body["booking"]}

    # 直接断言 id 有效：否则后续 GET 404 会把"id 恒为 0"这类缺陷
    # 伪装成别处的连锁失败，killed_by 指向不相干的用例。
    assert record["id"] > 0, f"bookingid 非法: {record['id']!r}"

    yield record

    api.delete(f"/booking/{record['id']}", headers=auth_headers)
    assert api.get(f"/booking/{record['id']}").status_code == 404, (
        f"清理失败，booking {record['id']} 仍存在，会污染后续用例"
    )


@pytest.fixture
def created_ids(api, auth_headers):
    """给负向用例用的清理收集器。

    负向用例经常"创建成功了但本该失败"，这些数据不会被 booking fixture
    接管。用这个 fixture 把漏网的 id 收集起来，teardown 统一删掉，
    避免脏数据留到后续用例。
    """
    ids: list[int] = []
    yield ids

    for bid in ids:
        api.delete(f"/booking/{bid}", headers=auth_headers)

