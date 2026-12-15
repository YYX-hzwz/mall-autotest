from __future__ import annotations

import time
import uuid

import pytest

from framework.assertions import assert_ok
from framework.client import ApiClient
from framework.helpers import clear_cart
from framework.settings import SETTINGS


@pytest.fixture(scope="session")
def admin_client() -> ApiClient:
    client = ApiClient(SETTINGS.admin_url)
    assert_ok(client.login_admin(SETTINGS.admin_user, SETTINGS.admin_pass))
    return client


@pytest.fixture(scope="session")
def member_client() -> ApiClient:
    client = ApiClient(SETTINGS.portal_url)
    assert_ok(client.login_member(SETTINGS.member_user, SETTINGS.member_pass))
    return client


@pytest.fixture(scope="session")
def other_member_client() -> ApiClient:
    client = ApiClient(SETTINGS.portal_url)
    assert_ok(
        client.login_member(
            SETTINGS.other_member_user,
            SETTINGS.other_member_pass,
        )
    )
    return client


@pytest.fixture
def fresh_admin_client() -> ApiClient:
    return ApiClient(SETTINGS.admin_url)


@pytest.fixture
def fresh_member_client() -> ApiClient:
    return ApiClient(SETTINGS.portal_url)


@pytest.fixture
def unique() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture
def clean_cart(member_client: ApiClient):
    clear_cart(member_client)
    yield
    clear_cart(member_client)


@pytest.fixture
def create_coupon(admin_client: ApiClient):
    def _create(**overrides):
        suffix = uuid.uuid4().hex[:8]
        now = int(time.time() * 1000)
        name = overrides.pop("name", f"autotest-{suffix}")
        publish_count = overrides.pop("publishCount", 100)
        payload = {
            "type": 0,
            "name": name,
            "platform": 0,
            "count": publish_count,
            "amount": 10.00,
            "perLimit": 1,
            "minPoint": 100.00,
            "startTime": now - 86_400_000,
            "endTime": now + 30 * 86_400_000,
            "useType": 0,
            "note": "autotest",
            "publishCount": publish_count,
            "useCount": 0,
            "receiveCount": 0,
            "enableTime": now - 60_000,
            "code": "",
            "memberLevel": 4,
            "productRelationList": [],
            "productCategoryRelationList": [],
        }
        payload.update(overrides)
        assert_ok(admin_client.post("/coupon/create", json=payload))
        data = assert_ok(
            admin_client.get(
                "/coupon/list",
                params={"name": name, "pageNum": 1, "pageSize": 10},
            )
        )
        rows = [
            row for row in (data.get("list") or []) if row.get("name") == name
        ]
        if not rows:
            raise AssertionError(f"创建优惠券后未查到 {name}")
        coupon_id = rows[0]["id"]
        return coupon_id, payload

    yield _create
