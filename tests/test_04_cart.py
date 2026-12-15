import pytest

from framework.assertions import assert_ok, json_body
from framework.helpers import add_cart_item, cart_items
from framework.settings import SETTINGS


def test_cart_add_and_list(member_client, clean_cart):
    item_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    items = cart_items(member_client)
    item = next(item for item in items if item["id"] == item_id)
    assert item["productId"] == SETTINGS.product_id
    assert item["productSkuId"] == SETTINGS.sku_id
    assert item["quantity"] == 1


def test_cart_update_quantity(member_client, clean_cart):
    item_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    assert_ok(
        member_client.get(
            "/cart/update/quantity",
            params={"id": item_id, "quantity": 2},
        )
    )
    item = next(item for item in cart_items(member_client) if item["id"] == item_id)
    assert item["quantity"] == 2


def test_cart_delete_item(member_client, clean_cart):
    item_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    assert_ok(member_client.post("/cart/delete", params={"ids": item_id}))
    assert all(item["id"] != item_id for item in cart_items(member_client))


def test_cart_clear(member_client, clean_cart):
    add_cart_item(member_client, SETTINGS.product_id, SETTINGS.sku_id)
    assert_ok(member_client.post("/cart/clear"))
    assert cart_items(member_client) == []


@pytest.mark.xfail(
    reason="BUG-MALL-004 购物车数量允许 0/负数，更新 -1 成功且落库",
    strict=False,
)
def test_cart_update_negative_quantity_rejected(member_client, clean_cart):
    item_id = add_cart_item(
        member_client,
        SETTINGS.product_id,
        SETTINGS.sku_id,
    )
    resp = member_client.get(
        "/cart/update/quantity",
        params={"id": item_id, "quantity": -1},
    )
    body = json_body(resp)
    item = next(item for item in cart_items(member_client) if item["id"] == item_id)
    assert body.get("code") != 200 or item["quantity"] > 0, (
        f"数量 -1 后库存行仍为负: body={body}, quantity={item['quantity']}"
    )


@pytest.mark.xfail(
    reason="BUG-MALL-005 加入不存在的商品/SKU 也返回成功并写入购物车",
    strict=False,
)
def test_cart_add_invalid_product_rejected(member_client, clean_cart):
    invalid_id = 987654321
    resp = member_client.post(
        "/cart/add",
        json={
            "productId": invalid_id,
            "productSkuId": invalid_id,
            "quantity": 1,
        },
    )
    body = json_body(resp)
    items = cart_items(member_client)
    assert body.get("code") != 200 and all(
        item["productId"] != invalid_id for item in items
    ), f"不存在的商品被加入购物车: body={body}, items={items}"
