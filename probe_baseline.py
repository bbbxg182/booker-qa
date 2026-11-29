"""基线行为实测：逐条验证候选缺陷是否真实存在。

这不是测试套件的一部分，是"写缺陷表之前必须先跑一遍"的验证脚本。
跑完把结果抄进 README 的缺陷表，不符的候选必须换掉。
"""

import json

import httpx

B = "http://127.0.0.1:3001"
c = httpx.Client(base_url=B, timeout=15.0)


def show(label, r):
    body = r.text
    if len(body) > 200:
        body = body[:200] + f"... (total {len(r.text)} chars)"
    print(f"  status={r.status_code}  body={body}")


print("=" * 60)
print("0. 基础可用性")
print("=" * 60)
r = c.get("/ping")
print(f"GET /ping -> {r.status_code} (期望 201)")

r = c.post("/auth", json={"username": "admin", "password": "password123"})
token = r.json().get("token")
print(f"POST /auth -> {r.status_code}, token={token[:8]}...")
H = {"Cookie": f"token={token}"}

print()
print("=" * 60)
print("DEF-001  checkin 晚于 checkout")
print("=" * 60)
r = c.post("/booking", json={
    "firstname": "QA", "lastname": "DefOne", "totalprice": 120, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-10", "checkout": "2026-12-01"},
})
show("POST /booking", r)
print(f"  >>> 判定: {'缺陷存在' if r.status_code == 200 else '基线已校验，不是缺陷'}")

print()
print("=" * 60)
print("DEF-004  totalprice 负数")
print("=" * 60)
r = c.post("/booking", json={
    "firstname": "QA", "lastname": "DefFour", "totalprice": -1, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
})
show("POST /booking", r)
print(f"  >>> 判定: {'缺陷存在' if r.status_code == 200 else '基线已校验，不是缺陷'}")

print()
print("=" * 60)
print("DEF-003  firstname 超长 (5000 字符)")
print("=" * 60)
r = c.post("/booking", json={
    "firstname": "A" * 5000, "lastname": "DefThree", "totalprice": 120, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
})
show("POST /booking", r)
print(f"  >>> 判定: {'缺陷存在' if r.status_code == 200 else '基线已校验，不是缺陷'}")

print()
print("=" * 60)
print("DEF-002  删除不存在的 id")
print("=" * 60)
r = c.delete("/booking/99999999", headers=H)
show("DELETE /booking/99999999", r)
print(f"  >>> 判定: {'缺陷存在(返回非404)' if r.status_code != 404 else '不是缺陷'}")

print()
print("=" * 60)
print("DEF-005  错误凭据")
print("=" * 60)
r = c.post("/auth", json={"username": "admin", "password": "wrong"})
show("POST /auth (wrong pwd)", r)
print(f"  >>> 判定: {'缺陷存在(非401)' if r.status_code != 401 else '不是缺陷'}")

print()
print("=" * 60)
print("附加探测：M2 前置条件 —— 详情接口是否回显 additionalneeds")
print("=" * 60)
r = c.post("/booking", json={
    "firstname": "QA", "lastname": "NeedsProbe", "totalprice": 120, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
    "additionalneeds": "Breakfast",
})
bid = r.json()["bookingid"]
echo = r.json()["booking"]
print(f"创建回显 additionalneeds = {echo.get('additionalneeds')!r}")
r2 = c.get(f"/booking/{bid}")
got = r2.json()
print(f"详情回查 additionalneeds = {got.get('additionalneeds')!r}")
print(f"  >>> 基线{'回显' if got.get('additionalneeds') == 'Breakfast' else '不回显'}，M2 变异体{'可观测' if got.get('additionalneeds') == 'Breakfast' else '不可观测'}")

print()
print("=" * 60)
print("附加探测：DELETE 成功返回码 / 无鉴权 PUT")
print("=" * 60)
r = c.delete(f"/booking/{bid}", headers=H)
print(f"DELETE 已存在 id -> {r.status_code}")
r = c.get(f"/booking/{bid}")
print(f"  删除后回查 -> {r.status_code} (期望 404)")

r = c.post("/booking", json={
    "firstname": "QA", "lastname": "AuthProbe", "totalprice": 120, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
})
bid2 = r.json()["bookingid"]
r = c.put(f"/booking/{bid2}", json={
    "firstname": "X", "lastname": "Y", "totalprice": 1, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
})
print(f"无鉴权 PUT -> {r.status_code} (期望 401/403)")
r = c.delete(f"/booking/{bid2}", headers=H)

c.close()
