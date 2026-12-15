import pytest

from framework.assertions import json_body
from framework.helpers import (
    add_cart_item,
    cancel_order,
    delete_order,
    generate_order,
    order_detail,
)
from framework.settings import SETTINGS


def _create_pending_order(member_client) -> int:
    cart_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    data = generate_order(member_client, [cart_id], SETTINGS.address_id)
    return data["order"]["id"]


def _cleanup_order(member_client, order_id: int) -> None:
    try:
        detail = order_detail(member_client, order_id)
        if detail.get("status") == 0:
            cancel_order(member_client, order_id)
    except Exception:
        pass
    try:
        delete_order(member_client, order_id)
    except Exception:
        pass


@pytest.mark.xfail(
    reason="BUG-MALL-003 会员可越权查看其他会员的订单详情",
    strict=False,
)
def test_member_cannot_view_other_members_order(
    member_client,
    other_member_client,
    clean_cart,
):
    order_id = _create_pending_order(member_client)
    try:
        resp = other_member_client.get(f"/order/detail/{order_id}")
        body = json_body(resp)
        assert body.get("code") != 200, f"越权查看订单详情成功: {body}"
    finally:
        _cleanup_order(member_client, order_id)


@pytest.mark.xfail(
    reason="BUG-MALL-003 会员可越权取消其他会员的未支付订单",
    strict=False,
)
def test_member_cannot_cancel_other_members_order(
    member_client,
    other_member_client,
    clean_cart,
):
    order_id = _create_pending_order(member_client)
    try:
        resp = other_member_client.post(
            "/order/cancelUserOrder",
            params={"orderId": order_id},
        )
        body = json_body(resp)
        detail = order_detail(member_client, order_id)
        assert body.get("code") != 200 and detail.get("status") == 0, (
            f"其他会员取消订单成功: cancel={body}, order={detail}"
        )
    finally:
        _cleanup_order(member_client, order_id)

