from framework.assertions import assert_ok
from framework.settings import SETTINGS


def test_admin_product_list(admin_client):
    data = assert_ok(
        admin_client.get("/product/list", params={"pageNum": 1, "pageSize": 5})
    )
    assert data["total"] > 0
    assert data["list"]


def test_admin_product_detail_has_skus(admin_client):
    data = assert_ok(admin_client.get(f"/product/updateInfo/{SETTINGS.product_id}"))
    assert data["id"] == SETTINGS.product_id
    assert data["publishStatus"] in (0, 1)
    skus = data.get("skuStockList") or []
    assert any(sku["id"] == SETTINGS.sku_id for sku in skus)


def test_admin_update_publish_status_roundtrip(admin_client):
    product_id = SETTINGS.product_id
    before = assert_ok(admin_client.get(f"/product/updateInfo/{product_id}"))[
        "publishStatus"
    ]
    try:
        assert_ok(
            admin_client.post(
                "/product/update/publishStatus",
                params={"ids": product_id, "publishStatus": 0},
            )
        )
        assert (
            assert_ok(admin_client.get(f"/product/updateInfo/{product_id}"))[
                "publishStatus"
            ]
            == 0
        )
    finally:
        assert_ok(
            admin_client.post(
                "/product/update/publishStatus",
                params={"ids": product_id, "publishStatus": before},
            )
        )
    assert (
        assert_ok(admin_client.get(f"/product/updateInfo/{product_id}"))[
            "publishStatus"
        ]
        == before
    )


def test_portal_home_content_has_hot_products(fresh_member_client):
    data = assert_ok(fresh_member_client.get("/home/content"))
    assert data["hotProductList"]
    assert data["advertiseList"]


def test_portal_search_by_keyword(fresh_member_client):
    data = assert_ok(
        fresh_member_client.get(
            "/product/search",
            params={"keyword": "华为", "pageNum": 1, "pageSize": 5},
        )
    )
    assert data["total"] >= 1
    assert data["list"]
    assert any("华为" in product.get("name", "") for product in data["list"])


def test_portal_product_detail(fresh_member_client):
    data = assert_ok(
        fresh_member_client.get(f"/product/detail/{SETTINGS.product_id}")
    )
    assert data["product"]["id"] == SETTINGS.product_id
    assert data["skuStockList"]
    assert "couponList" in data


def test_portal_brand_recommend(fresh_member_client):
    data = assert_ok(
        fresh_member_client.get(
            "/brand/recommendList",
            params={"pageNum": 1, "pageSize": 6},
        )
    )
    assert data


def test_portal_category_tree(fresh_member_client):
    data = assert_ok(fresh_member_client.get("/product/categoryTreeList"))
    assert data
    assert data[0]["children"] is not None
