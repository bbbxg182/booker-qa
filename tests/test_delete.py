import allure
import pytest

pytestmark = allure.feature("删除")


@allure.story("删除后回查确认")
@allure.severity(allure.severity_level.BLOCKER)
@pytest.mark.smoke
def test_delete_then_get_returns_404(api, booking, auth_headers):
    """删除后用详情接口回查确认——DELETE 的返回码本身不可信。"""
    r = api.delete(f"/booking/{booking['id']}", headers=auth_headers)
    assert r.status_code in (200, 201, 204), f"删除失败: {r.status_code}"
    assert api.get(f"/booking/{booking['id']}").status_code == 404


@allure.story("无鉴权 DELETE 被拒绝")
@allure.severity(allure.severity_level.CRITICAL)
def test_delete_without_auth_is_rejected(api, booking):
    r = api.delete(f"/booking/{booking['id']}")
    assert r.status_code in (401, 403), f"无鉴权 DELETE 未被拒绝: {r.status_code}"
    assert api.get(f"/booking/{booking['id']}").status_code == 200, "被拒绝的删除不应生效"
