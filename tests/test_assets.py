from datetime import date
from decimal import Decimal

from app.schemas.asset import AssetCreate, AssetType
from app.services.asset_service import create_asset


def test_create_asset_persists_purchase_date_and_price(db_session):
    data = AssetCreate(
        asset_name="Office laptop",
        asset_type=AssetType.LAPTOP,
        serial_number="LAPTOP-001",
        purchase_date=date(2026, 12, 1),
        purchase_price=Decimal("1250.00"),
    )

    asset = create_asset(data, db_session)

    assert asset.purchase_date == date(2026, 12, 1)
    assert asset.purchase_price == Decimal("1250.00")
