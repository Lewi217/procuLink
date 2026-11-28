"""
Seed a demo dataset: 1 admin, 2 suppliers, 3 manufacturers, a catalog, and partially
filled pools. Safe to re-run (skips users/items that already exist).

    uv run python -m app.scripts.seed_demo

All demo passwords are listed in DEMO_ACCOUNTS below. Do NOT run against production.
"""
import asyncio
import sys

from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.base import AsyncSessionLocal
from app.models.catalog import CatalogItem, CatalogCategory as C, CatalogUnit as U
from app.models.rfq import RFQ
from app.models.user import User, UserRole, BusinessType
from app.schemas.rfq import RFQCreate
from app.services import rfq_service

DEMO_ACCOUNTS = [
    # phone, password, role, full name, business, county, business type
    ("+254700000001", "Admin@1234", UserRole.ADMIN, "Platform Admin", "ProcuLink", "Nairobi", None),
    ("+254711000001", "Supplier@123", UserRole.SUPPLIER, "Peter Kariuki", "Kariuki Hardware Ltd", "Nairobi", None),
    ("+254711000002", "Supplier@123", UserRole.SUPPLIER, "Grace Achieng", "Nairobi Metals & Timber", "Kiambu", None),
    ("+254722000001", "Maker@1234", UserRole.MANUFACTURER, "James Mwangi", "Mwangi Metal Works", "Nairobi", BusinessType.METAL_FABRICATION),
    ("+254722000002", "Maker@1234", UserRole.MANUFACTURER, "Esther Wanjiru", "Wanjiru Carpentry", "Kiambu", BusinessType.CARPENTRY),
    ("+254722000003", "Maker@1234", UserRole.MANUFACTURER, "Brian Otieno", "Otieno Gates & Grills", "Nairobi", BusinessType.METAL_FABRICATION),
]

CATALOG = {
    "+254711000001": [
        ("Mild steel sheets, 3mm", C.METAL, U.SHEET, 1800, 1450, 60, 210),
        ("Galvanized iron sheets, 28 gauge", C.METAL, U.SHEET, 950, 780, 100, 500),
        ("Corrugated iron sheets, 32 gauge", C.METAL, U.SHEET, 850, 690, 120, 340),
        ("Mild steel angle bar, 40x40x4mm", C.METAL, U.METER, 280, 220, 200, 1500),
        ("Mild steel flat bar, 40x6mm", C.METAL, U.KG, 160, 130, 1000, 2400),
        ("Door hinges, heavy duty", C.METAL, U.PIECE, 120, 85, 200, 1200),
        ("Polypropylene woven bags, 50kg", C.PACKAGING, U.PIECE, 35, 25, 500, 10000),
    ],
    "+254711000002": [
        ("Hardwood timber planks, 2x4 inch", C.TIMBER, U.METER, 180, 140, 300, 2000),
        ("Softwood timber, 2x2 inch", C.TIMBER, U.METER, 90, 72, 500, 5000),
        ("Portland cement, 50kg bag", C.CHEMICAL, U.BAG, 780, 650, 50, 800),
        ("Industrial paint thinner", C.CHEMICAL, U.LITRE, 120, 95, 100, 600),
        ("GI wire nails, 4 inch", C.METAL, U.KG, 150, 120, 200, 3000),
    ],
}

# (manufacturer phone, item name, qty, raw text) — partially fills some pools
STARTER_RFQS = [
    ("+254722000002", "Mild steel sheets, 3mm", 18, "Nahitaji mabati 18 ya 3mm"),
    ("+254722000003", "Mild steel sheets, 3mm", 22, "I need 22 mild steel sheets 3mm for gates"),
    ("+254722000002", "Hardwood timber planks, 2x4 inch", 120, "Mbao 120 meters 2x4 hardwood"),
    ("+254722000003", "Mild steel flat bar, 40x6mm", 600, "600 kg flat bars 40x6"),
    ("+254722000002", "Portland cement, 50kg bag", 20, "Saruji magunia 20"),
]


async def seed():
    async with AsyncSessionLocal() as db:
        users = {}
        for phone, pw, role, name, biz, county, btype in DEMO_ACCOUNTS:
            user = (await db.execute(select(User).where(User.phone_number == phone))).scalars().first()
            if not user:
                user = User(
                    phone_number=phone, password_hash=get_password_hash(pw), role=role, full_name=name,
                    business_name=biz, county=county, business_type=btype,
                    is_active=True, is_verified=role != UserRole.MANUFACTURER,
                )
                db.add(user)
                await db.flush()
                print(f"  + {role.value:<12} {phone}  {biz}")
            users[phone] = user
        await db.commit()

        items = {}
        for phone, rows in CATALOG.items():
            for name, cat, unit, retail, bulk, threshold, stock in rows:
                item = (await db.execute(select(CatalogItem).where(
                    CatalogItem.name == name, CatalogItem.supplier_id == users[phone].id))).scalars().first()
                if not item:
                    item = CatalogItem(
                        supplier_id=users[phone].id, name=name, category=cat, unit=unit,
                        retail_price_per_unit=retail, bulk_price_per_unit=bulk,
                        bulk_threshold_quantity=threshold, stock_quantity=stock,
                    )
                    db.add(item)
                    await db.flush()
                items[name] = item
        await db.commit()
        print(f"  catalog: {len(items)} items")

        has_rfqs = (await db.execute(select(RFQ.id).limit(1))).first()
        if not has_rfqs:
            for phone, item_name, qty, text in STARTER_RFQS:
                await rfq_service.submit_rfq(db, users[phone], RFQCreate(
                    raw_text=text, matched_catalog_item_id=items[item_name].id, quantity=qty,
                ))
            print(f"  rfqs: {len(STARTER_RFQS)} starter RFQs pooled")

    print("\nDemo logins (phone / password):")
    for phone, pw, role, _n, biz, *_ in DEMO_ACCOUNTS:
        print(f"  {role.value:<12} {phone}  {pw:<13} {biz}")


if __name__ == "__main__":
    if not settings.is_development and "--force" not in sys.argv:
        sys.exit("Refusing to seed demo data outside ENVIRONMENT=development (pass --force to override).")
    asyncio.run(seed())
