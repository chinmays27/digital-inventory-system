from decimal import Decimal
from app import app
from models.product import (
    create_product,
    get_products,
    get_product_by_id,
    update_product,
    restock_product,
    delete_product,
)


def test_unauthorized_inventory_access_redirects():
    """Verify unauthenticated requests to /inventory/ are blocked and redirected to /login."""
    client = app.test_client()
    response = client.get("/inventory/", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_and_invalid_product_validation():
    """Verify admin login works and negative product prices are rejected."""
    client = app.test_client()

    # Log in as admin
    login_resp = client.post(
        "/login",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200
    assert b"Business Overview Dashboard" in login_resp.data

    # Attempt to submit negative price
    bad_resp = client.post(
        "/inventory/add",
        data={
            "product_name": "Invalid Price Item",
            "sku": "TEST-INVALID-01",
            "category_id": "1",
            "purchase_price": "-50",
            "selling_price": "100",
            "quantity_in_stock": "5",
            "min_stock_level": "2",
        },
        follow_redirects=True,
    )
    assert bad_resp.status_code == 200
    assert b"Prices cannot be negative." in bad_resp.data


def test_product_crud_search_and_restock():
    """Verify Create, Read/Search, Update, Restock, and Delete against MySQL 8."""
    test_sku = "PYTEST-INV-001"
    created_id = None

    try:
        # 1. Create
        ok, msg = create_product(
            sku=test_sku,
            product_name="Pytest Sample Detergent",
            category_id=1,
            purchase_price=Decimal("90.00"),
            selling_price=Decimal("120.00"),
            quantity_in_stock=10,
            min_stock_level=4,
            user_id=None,
        )
        assert ok is True, msg

        # 2. Search
        matches = get_products(search_query=test_sku)
        assert len(matches) == 1
        created_id = matches[0]["product_id"]
        assert matches[0]["quantity_in_stock"] == 10

        # 3. Update price
        ok_upd, _ = update_product(
            product_id=created_id,
            sku=test_sku,
            product_name="Pytest Sample Detergent Updated",
            category_id=1,
            purchase_price=Decimal("95.00"),
            selling_price=Decimal("130.00"),
            quantity_in_stock=10,
            min_stock_level=4,
            user_id=None,
        )
        assert ok_upd is True
        updated = get_product_by_id(created_id)
        assert float(updated["selling_price"]) == 130.00

        # 4. Restock
        ok_restock, _ = restock_product(created_id, 5, "Pytest restock")
        assert ok_restock is True
        restocked = get_product_by_id(created_id)
        assert restocked["quantity_in_stock"] == 15

    finally:
        # 5. Cleanup / Delete
        if created_id is not None:
            ok_del, _ = delete_product(created_id)
            assert ok_del is True
            assert get_product_by_id(created_id) is None