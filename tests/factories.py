"""测试数据工厂。

放在 tests/ 下而不是 conftest，避免 `from conftest import ...` 这种
依赖 pytest prepend 导入行为的写法（加 --import-mode=importlib 会断）。
"""

from datetime import date, timedelta
from uuid import uuid4


def make_payload(**overrides) -> dict:
    """生成一条 booking 请求体。

    lastname 带随机后缀，使过滤查询能把自己从全库数据里精确摘出来，
    不依赖遍历或固定 id。
    """
    today = date.today()
    payload = {
        "firstname": "QA",
        "lastname": f"Auto{uuid4().hex[:8]}",
        "totalprice": 120,
        "depositpaid": True,
        "bookingdates": {
            "checkin": (today + timedelta(days=1)).isoformat(),
            "checkout": (today + timedelta(days=3)).isoformat(),
        },
        "additionalneeds": "Breakfast",
    }
    payload.update(overrides)
    return payload


# 业务关键字段：跨接口一致性断言只锁这几项。
# 不用整字典相等，避免服务端补默认字段 / trim 空白时假红。
KEY_FIELDS = ("firstname", "lastname", "totalprice", "depositpaid", "bookingdates")
