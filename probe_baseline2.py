"""第二轮探测：为缺陷表补充候选，并核实边界行为。"""

import httpx

B = "http://127.0.0.1:3001"
c = httpx.Client(base_url=B, timeout=15.0)

token = c.post("/auth", json={"username": "admin", "password": "password123"}).json()["token"]
H = {"Cookie": f"token={token}"}

GOOD = {
    "firstname": "QA", "lastname": "Probe", "totalprice": 120, "depositpaid": True,
    "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-03"},
}


def probe(label, method, path, **kw):
    r = c.request(method, path, **kw)
    body = r.text if len(r.text) <= 160 else r.text[:160] + f"...({len(r.text)}c)"
    print(f"{label:<44} -> {r.status_code:<4} {body}")
    return r


print("=" * 78)
print("A. 缺失必填字段")
print("=" * 78)
for miss in ("firstname", "lastname", "totalprice", "depositpaid", "bookingdates"):
    p = {k: v for k, v in GOOD.items() if k != miss}
    probe(f"缺 {miss}", "POST", "/booking", json=p)

print()
print("=" * 78)
print("B. 类型错误")
print("=" * 78)
probe("totalprice 字符串 'abc'", "POST", "/booking", json={**GOOD, "totalprice": "abc"})
probe("depositpaid 字符串 'yes'", "POST", "/booking", json={**GOOD, "depositpaid": "yes"})
probe("bookingdates 是字符串", "POST", "/booking", json={**GOOD, "bookingdates": "2026-12-01"})
probe("firstname 是数字", "POST", "/booking", json={**GOOD, "firstname": 12345})

print()
print("=" * 78)
print("C. 日期格式与区间")
print("=" * 78)
probe("checkin 非法格式 'not-a-date'", "POST", "/booking",
      json={**GOOD, "bookingdates": {"checkin": "not-a-date", "checkout": "2026-12-03"}})
probe("checkin == checkout", "POST", "/booking",
      json={**GOOD, "bookingdates": {"checkin": "2026-12-03", "checkout": "2026-12-03"}})
probe("checkin 早于今天(过去日期)", "POST", "/booking",
      json={**GOOD, "bookingdates": {"checkin": "2020-01-01", "checkout": "2020-01-02"}})

print()
print("=" * 78)
print("D. 操作不存在的资源")
print("=" * 78)
probe("GET   /booking/99999999", "GET", "/booking/99999999")
probe("PUT   /booking/99999999 (带鉴权)", "PUT", "/booking/99999999", json=GOOD, headers=H)
probe("PATCH /booking/99999999 (带鉴权)", "PATCH", "/booking/99999999",
      json={"firstname": "X"}, headers=H)
probe("DELETE /booking/99999999 (带鉴权)", "DELETE", "/booking/99999999", headers=H)

print()
print("=" * 78)
print("E. 鉴权边界")
print("=" * 78)
probe("PUT 无 Cookie", "PUT", "/booking/1", json=GOOD)
probe("PUT 错误 token", "PUT", "/booking/1", json=GOOD, headers={"Cookie": "token=garbage"})
probe("PUT Basic Auth 错误密码", "PUT", "/booking/1", json=GOOD,
      headers={"Authorization": "Basic YWRtaW46d3Jvbmc="})
probe("DELETE 无 Cookie", "DELETE", "/booking/1")

print()
print("=" * 78)
print("F. 过滤查询")
print("=" * 78)
probe("过滤不存在的 lastname", "GET", "/booking", params={"lastname": "NoSuchPerson"})
probe("过滤 + 不存在 firstname", "GET", "/booking",
      params={"firstname": "NoSuch", "lastname": "NoSuch"})
probe("过滤 checkin 日期", "GET", "/booking", params={"checkin": "2026-12-01"})

print()
print("=" * 78)
print("G. 清理本轮探测数据")
print("=" * 78)
lst = c.get("/booking").json()
targets = []
for item in lst:
    d = c.get(f"/booking/{item['bookingid']}").json()
    if d.get("lastname") in ("Probe", "DefOne", "DefFour", "DefThree", "NeedsProbe"):
        targets.append(item["bookingid"])
for bid in targets:
    c.delete(f"/booking/{bid}", headers=H)
print(f"清理 {len(targets)} 条探测数据: {targets}")
print(f"剩余记录数: {len(c.get('/booking').json())}")

c.close()
