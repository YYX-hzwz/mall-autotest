from framework.assertions import assert_error, assert_ok
from framework.helpers import available_coupon_ids, claim_coupon


def test_admin_create_and_list_coupon(admin_client, create_coupon):
    coupon_id, payload = create_coupon()
    data = assert_ok(
        admin_client.get(
            "/coupon/list",
            params={"name": payload["name"], "pageNum": 1, "pageSize": 10},
        )
    )
    assert any(row["id"] == coupon_id for row in data.get("list") or [])

    detail = assert_ok(admin_client.get(f"/coupon/{coupon_id}"))
    assert detail["name"] == payload["name"]
    assert float(detail["amount"]) == 10.0
    assert detail["perLimit"] == 1
    assert detail["minPoint"] == 100.0


def test_admin_update_coupon(admin_client, create_coupon):
    coupon_id, payload = create_coupon()
    new_name = payload["name"] + "-updated"
    update_payload = dict(payload)
    update_payload["name"] = new_name
    update_payload["amount"] = 15.0
    update_payload["perLimit"] = 2
    assert_ok(
        admin_client.post(
            f"/coupon/update/{coupon_id}",
            json=update_payload,
        )
    )
    detail = assert_ok(admin_client.get(f"/coupon/{coupon_id}"))
    assert detail["name"] == new_name
    assert float(detail["amount"]) == 15.0
    assert detail["perLimit"] == 2


def test_admin_delete_coupon(admin_client, create_coupon):
    coupon_id, payload = create_coupon()
    assert_ok(admin_client.post(f"/coupon/delete/{coupon_id}"))
    data = assert_ok(
        admin_client.get(
            "/coupon/list",
            params={"name": payload["name"], "pageNum": 1, "pageSize": 10},
        )
    )
    assert not any(row["id"] == coupon_id for row in data.get("list") or [])


def test_member_can_claim_coupon(member_client, create_coupon):
    coupon_id, _ = create_coupon()
    assert_ok(claim_coupon(member_client, coupon_id))
    assert coupon_id in available_coupon_ids(member_client)


def test_member_duplicate_claim_rejected(member_client, create_coupon):
    coupon_id, _ = create_coupon()
    assert_ok(claim_coupon(member_client, coupon_id))
    body = assert_error(claim_coupon(member_client, coupon_id))
    assert "领取" in body.get("message", "")


def test_member_claim_nonexistent_coupon_rejected(member_client):
    body = assert_error(claim_coupon(member_client, 99999999))
    assert "优惠券" in body.get("message", "")


def test_member_coupon_history_contains_claim(member_client, create_coupon):
    coupon_id, _ = create_coupon()
    assert_ok(claim_coupon(member_client, coupon_id))
    history = assert_ok(
        member_client.get(
            "/member/coupon/listHistory",
            params={"useStatus": 0},
        )
    )
    assert any(row.get("couponId") == coupon_id for row in history or [])
