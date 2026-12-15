from framework.assertions import assert_ok
from framework.helpers import (
    add_cart_item,
    available_coupon_ids,
    cancel_order,
    claim_coupon,
    delete_order,
    generate_confirm_order,
    generate_order,
    order_detail,
)
from framework.settings import SETTINGS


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


def test_generate_confirm_order_contains_cart_address_and_coupon(
    member_client,
    create_coupon,
    clean_cart,
):
    coupon_id, _ = create_coupon()
    assert_ok(claim_coupon(member_client, coupon_id))
    cart_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )

    confirm = generate_confirm_order(member_client, [cart_id])
    assert any(
        item["id"] == cart_id for item in confirm.get("cartPromotionItemList") or []
    )
    assert any(
        address["id"] == SETTINGS.address_id
        for address in confirm.get("memberReceiveAddressList") or []
    )
    assert any(
        coupon["couponId"] == coupon_id
        for coupon in confirm.get("couponHistoryDetailList") or []
    )
    assert float(confirm["calcAmount"]["totalAmount"]) > 0


def test_generate_order_with_coupon_and_cancel_restores_coupon(
    admin_client,
    member_client,
    create_coupon,
    clean_cart,
):
    coupon_id, _ = create_coupon()
    assert_ok(claim_coupon(member_client, coupon_id))
    cart_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )

    order_id: int | None = None
    try:
        order_data = generate_order(
            member_client,
            [cart_id],
            SETTINGS.address_id,
            coupon_id=coupon_id,
        )
        order = order_data["order"]
        order_id = order["id"]
        order_sn = order["orderSn"]
        assert order["status"] == 0
        assert float(order["couponAmount"]) > 0

        detail = order_detail(member_client, order_id)
        assert detail["status"] == 0
        assert coupon_id not in available_coupon_ids(member_client)

        admin_detail = assert_ok(admin_client.get(f"/order/{order_id}"))
        assert admin_detail["memberUsername"] == SETTINGS.member_user
        assert admin_detail["orderSn"] == order_sn

        admin_list = assert_ok(
            admin_client.get(
                "/order/list",
                params={"orderSn": order_sn, "pageNum": 1, "pageSize": 5},
            )
        )
        assert any(row["orderSn"] == order_sn for row in admin_list.get("list") or [])

        cancel_order(member_client, order_id)
        detail = order_detail(member_client, order_id)
        assert detail["status"] == 4
        assert coupon_id in available_coupon_ids(member_client)

        delete_order(member_client, order_id)
        order_id = None
    finally:
        if order_id is not None:
            _cleanup_order(member_client, order_id)

