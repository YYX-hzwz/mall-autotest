import concurrent.futures
import threading

import pytest
import requests

from framework.helpers import (
    add_cart_item,
    cancel_order,
    delete_order,
    order_detail,
)
from framework.settings import SETTINGS


@pytest.mark.xfail(
    reason="BUG-MALL-001 并发领取优惠券会突破 perLimit",
    strict=False,
)
def test_concurrent_coupon_claim_respects_per_limit(member_client, create_coupon):
    coupon_id, _ = create_coupon()
    headers = {"Authorization": f"Bearer {member_client.token}"}
    url = f"{SETTINGS.portal_url}/member/coupon/add/{coupon_id}"
    barrier = threading.Barrier(10)

    def claim(_: int) -> dict:
        try:
            barrier.wait(timeout=SETTINGS.timeout)
            return requests.post(
                url,
                headers=headers,
                timeout=SETTINGS.timeout,
            ).json()
        except Exception as exc:  # noqa: BLE001
            return {"code": "ERR", "message": str(exc)}

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(claim, range(10)))
    successes = [body for body in results if body.get("code") == 200]
    assert len(successes) <= 1, (
        f"perLimit=1 但同一会员并发领取成功 {len(successes)} 次: {results}"
    )


@pytest.mark.xfail(
    reason="BUG-MALL-002 同一购物车并发下单生成多笔订单并破坏库存锁",
    strict=False,
)
def test_concurrent_order_generation_is_idempotent(member_client, clean_cart):
    cart_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    headers = {"Authorization": f"Bearer {member_client.token}"}
    url = f"{SETTINGS.portal_url}/order/generateOrder"
    payload = {
        "memberReceiveAddressId": SETTINGS.address_id,
        "useIntegration": 0,
        "payType": 0,
        "cartIds": [cart_id],
    }

    def generate(_: int):
        try:
            body = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=SETTINGS.timeout,
            ).json()
        except Exception as exc:  # noqa: BLE001
            return {"code": "ERR", "message": str(exc)}, None
        order_id = None
        if body.get("code") == 200:
            order_id = body["data"]["order"]["id"]
        return body, order_id

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(generate, range(5)))
    order_ids = [order_id for _, order_id in results if order_id]
    try:
        assert len(order_ids) <= 1, (
            f"同一购物车并发下单生成 {len(order_ids)} 笔订单: {order_ids}"
        )
    finally:
        for order_id in order_ids:
            try:
                detail = order_detail(member_client, order_id)
                if detail.get("status") == 0:
                    cancel_order(member_client, order_id)
            except Exception:  # noqa: BLE001
                pass
            try:
                delete_order(member_client, order_id)
            except Exception:  # noqa: BLE001
                pass
        member_client.post("/cart/clear")
