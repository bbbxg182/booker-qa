import pytest


@pytest.mark.smoke
def test_valid_credentials_return_token(token):
    assert isinstance(token, str) and token, f"token 非法: {token!r}"


def test_token_grants_write_access(api, booking, auth_headers):
    """token 不只是拿到了字符串，得能真正通过鉴权。"""
    new = dict(booking["payload"])
    new["firstname"] = "TokenWorks"
    r = api.put(f"/booking/{booking['id']}", json=new, headers=auth_headers)
    assert r.status_code == 200
    assert api.get(f"/booking/{booking['id']}").json()["firstname"] == "TokenWorks"
