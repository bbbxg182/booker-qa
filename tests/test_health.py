import allure
import pytest

pytestmark = allure.feature("健康检查")


@allure.story("ping 返回 201")
@allure.severity(allure.severity_level.BLOCKER)
@pytest.mark.smoke
def test_ping_returns_created(api):
    """健康检查。restful-booker 的 /ping 正常返回 201（不是 200）。"""
    r = api.get("/ping")
    assert r.status_code == 201


@allure.story("未知路由返回 404")
@allure.severity(allure.severity_level.MINOR)
def test_unknown_route_returns_404(api):
    assert api.get("/no-such-endpoint").status_code == 404
