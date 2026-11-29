import allure
import pytest

pytestmark = allure.feature("鉴权")


@allure.story("正确凭据返回 token")
@allure.severity(allure.severity_level.BLOCKER)
@pytest.mark.smoke
def test_valid_credentials_return_token(token):
    assert isinstance(token, str) and token, f"token 非法: {token!r}"


@allure.story("token 可实际通过鉴权")
@allure.severity(allure.severity_level.CRITICAL)
def test_token_grants_write_access(api, booking, auth_headers):
    """token 不只是拿到了字符串，得能真正通过鉴权。"""
    new = dict(booking["payload"])
    new["firstname"] = "TokenWorks"
    r = api.put(f"/booking/{booking['id']}", json=new, headers=auth_headers)
    assert r.status_code == 200
    assert api.get(f"/booking/{booking['id']}").json()["firstname"] == "TokenWorks"
