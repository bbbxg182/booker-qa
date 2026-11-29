import allure
import jsonschema
import pytest

from tests.factories import KEY_FIELDS
from tests.schemas import BOOKING_SCHEMA, CREATE_RESPONSE_SCHEMA

pytestmark = allure.feature("创建")


@allure.story("创建后跨接口一致性")
@allure.severity(allure.severity_level.BLOCKER)
@pytest.mark.smoke
def test_create_then_read_back_consistent(api, booking):
    """三方一致性：提交 payload / 创建响应回显 / 详情接口回查。

    逐字段比较而非整字典相等——整字典相等会在服务端补默认字段、
    trim 空白、additionalneeds 缺省为 null 时假红。
    """
    created = booking["echo"]
    fetched = api.get(f"/booking/{booking['id']}").json()

    jsonschema.validate(fetched, BOOKING_SCHEMA)

    for field in KEY_FIELDS:
        assert fetched[field] == created[field] == booking["payload"][field], (
            f"字段 {field} 三方不一致: "
            f"fetched={fetched.get(field)!r} created={created.get(field)!r} "
            f"sent={booking['payload'].get(field)!r}"
        )


@allure.story("创建响应结构契约")
@allure.severity(allure.severity_level.NORMAL)
def test_create_response_schema(api, booking):
    """创建响应结构契约：bookingid 为整数、booking 嵌套对象字段齐全。"""
    envelope = {"bookingid": booking["id"], "booking": booking["echo"]}
    jsonschema.validate(envelope, CREATE_RESPONSE_SCHEMA)
