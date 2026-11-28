import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional

from pydantic import Field, model_validator

from app.models.catalog import CatalogCategory, CatalogUnit
from app.utils.responses import CamelModel


class CatalogItemCreate(CamelModel):
    name: str = Field(..., min_length=2, max_length=255)
    category: CatalogCategory
    unit: CatalogUnit
    retail_price_per_unit: Decimal = Field(..., gt=0)
    bulk_price_per_unit: Decimal = Field(..., gt=0)
    bulk_threshold_quantity: int = Field(..., gt=0)
    stock_quantity: int = Field(0, ge=0)

    @model_validator(mode="after")
    def _bulk_cheaper(self):
        if self.bulk_price_per_unit > self.retail_price_per_unit:
            raise ValueError("bulkPricePerUnit cannot be higher than retailPricePerUnit")
        return self


class CatalogItemUpdate(CamelModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    category: Optional[CatalogCategory] = None
    unit: Optional[CatalogUnit] = None
    retail_price_per_unit: Optional[Decimal] = Field(None, gt=0)
    bulk_price_per_unit: Optional[Decimal] = Field(None, gt=0)
    bulk_threshold_quantity: Optional[int] = Field(None, gt=0)
    stock_quantity: Optional[int] = Field(None, ge=0)


class CatalogItemRead(CamelModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: Optional[str] = None
    supplier_county: Optional[str] = None
    name: str
    category: CatalogCategory
    unit: CatalogUnit
    retail_price_per_unit: float
    bulk_price_per_unit: float
    bulk_threshold_quantity: int
    stock_quantity: int
    created_at: datetime
    updated_at: datetime
