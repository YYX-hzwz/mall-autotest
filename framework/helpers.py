from __future__ import annotations

from typing import Any

from .assertions import assert_ok


def product_detail(admin_client, product_id: int) -> dict[str, Any]:
    return assert_ok(admin_client.get(f"/product/updateInfo/{product_id}"))


def sku_stock(admin_client, product_id: int, sku_id: int) -> dict[str, Any]:
    detail = product_detail(admin_client, product_id)
    for sku in detail.get("skuStockList") or []:
        if sku.get("id") == sku_id:
            return sku
    raise AssertionError(f"SKU {sku_id} 不在商品 {product_id} 的 SKU 中")


def add_cart_item(member_client, product_id: int, sku_id: int, quantity: int = 1) -> int:
    assert_ok(
        member_client.post(
            "/cart/add",
            json={
                "productId": product_id,
                "productSkuId": sku_id,
                "quantity": quantity,
            },
        )
    )
    items = assert_ok(member_client.get("/cart/list")) or []
    candidates = [
        item
        for item in items
        if item.get("productId") == product_id and item.get("productSkuId") == sku_id
    ]
    if not candidates:
        raise AssertionError(f"购物车中没有商品 {product_id}/SKU {sku_id}")
    return max(item["id"] for item in candidates)


def cart_items(member_client) -> list[dict[str, Any]]:
    return assert_ok(member_client.get("/cart/list")) or []


def clear_cart(member_client) -> None:
    member_client.post("/cart/clear")


def claim_coupon(member_client, coupon_id: int):
    return member_client.post(f"/member/coupon/add/{coupon_id}")


def available_coupon_ids(member_client) -> set[int]:
    data = assert_ok(
        member_client.get("/member/coupon/list", params={"useStatus": 0})
    )
    return {coupon.get("id") for coupon in (data or [])}


def generate_confirm_order(member_client, cart_ids: list[int]) -> dict[str, Any]:
    return assert_ok(
        member_client.post(
            "/order/generateConfirmOrder",
            json=cart_ids,
        )
    )


def generate_order(
    member_client,
    cart_ids: list[int],
    address_id: int,
    coupon_id: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "memberReceiveAddressId": address_id,
        "useIntegration": 0,
        "payType": 0,
        "cartIds": cart_ids,
    }
    if coupon_id is not None:
        payload["couponId"] = coupon_id
    return assert_ok(member_client.post("/order/generateOrder", json=payload))


def order_detail(member_client, order_id: int) -> dict[str, Any]:
    return assert_ok(member_client.get(f"/order/detail/{order_id}"))


def cancel_order(member_client, order_id: int) -> None:
    assert_ok(
        member_client.post(
            "/order/cancelUserOrder",
            params={"orderId": order_id},
        )
    )


def delete_order(member_client, order_id: int) -> None:
    assert_ok(
        member_client.post(
            "/order/deleteOrder",
            params={"orderId": order_id},
        )
    )

