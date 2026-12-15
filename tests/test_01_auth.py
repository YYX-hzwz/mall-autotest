from framework.assertions import assert_error, assert_ok, assert_rejected
from framework.client import ApiClient
from framework.settings import SETTINGS


def test_admin_login_success(fresh_admin_client):
    data = assert_ok(
        fresh_admin_client.login_admin(SETTINGS.admin_user, SETTINGS.admin_pass)
    )
    assert data["tokenHead"] == "Bearer "
    assert data["token"]


def test_admin_login_wrong_password(fresh_admin_client):
    body = assert_error(
        fresh_admin_client.login_admin(SETTINGS.admin_user, "definitely-wrong")
    )
    assert "密码" in body.get("message", "") or "账号" in body.get("message", "")


def test_admin_protected_api_requires_token(fresh_admin_client):
    resp = fresh_admin_client.get("/product/list", params={"pageNum": 1, "pageSize": 1})
    assert_rejected(resp)


def test_member_login_success(fresh_member_client):
    data = assert_ok(
        fresh_member_client.login_member(
            SETTINGS.member_user,
            SETTINGS.member_pass,
        )
    )
    assert data["tokenHead"] == "Bearer "
    assert data["token"]


def test_member_login_wrong_password(fresh_member_client):
    assert_error(
        fresh_member_client.login_member(
            SETTINGS.member_user,
            "definitely-wrong",
        )
    )


def test_member_protected_api_requires_token(fresh_member_client):
    resp = fresh_member_client.get("/member/address/list")
    assert_rejected(resp)


def test_admin_token_cannot_access_portal_api(admin_client):
    client = ApiClient(SETTINGS.portal_url, token=admin_client.token)
    assert_rejected(client.get("/member/address/list"))


def test_member_token_cannot_access_admin_api(member_client):
    client = ApiClient(SETTINGS.admin_url, token=member_client.token)
    assert_rejected(client.get("/product/list", params={"pageNum": 1, "pageSize": 1}))


def test_public_home_content_without_token(fresh_member_client):
    data = assert_ok(fresh_member_client.get("/home/content"))
    for key in ("advertiseList", "brandList", "hotProductList", "newProductList"):
        assert key in data
    assert data["hotProductList"]

