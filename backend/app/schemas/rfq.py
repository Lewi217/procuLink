import uuid
from datetime import datetime
from typing import Optional, List

from pydantic import Field

from app.models.rfq import InputChannel, RFQStatus
from app.utils.responses import CamelModel


class RFQParseRequest(CamelModel):
    raw_text: str = Field(..., min_length=3, max_length=1000)
    input_channel: InputChannel = InputChannel.APP_TEXT


class ParsedItem(CamelModel):
    material: Optional[str] = None
    matched_catalog_item_id: Optional[uuid.UUID] = None
    matched_catalog_item_name: Optional[str] = None
    quantity: Optional[int] = None
    unit: Optional[str] = None
    notes: Optional[str] = None


class AlternativeMatch(CamelModel):
    catalog_item_id: uuid.UUID
    catalog_item_name: str
    confidence: float


class RFQParseResponse(CamelModel):
    parsed: ParsedItem
    parse_confidence: float
    alternative_matches: List[AlternativeMatch] = []


class RFQCreate(CamelModel):
    raw_text: str = Field(..., min_length=1, max_length=1000)
    input_channel: InputChannel = InputChannel.APP_TEXT
    matched_catalog_item_id: uuid.UUID
    quantity: int = Field(..., gt=0)
    unit: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=1000)
    parse_confidence: Optional[float] = Field(None, ge=0, le=1)
    client_generated_id: Optional[uuid.UUID] = None


class RFQUpdate(CamelModel):
    matched_catalog_item_id: Optional[uuid.UUID] = None
    quantity: Optional[int] = Field(None, gt=0)
    unit: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=1000)


class RFQParsedRead(CamelModel):
    material: Optional[str] = None
    matched_catalog_item_id: Optional[uuid.UUID] = None
    quantity: Optional[int] = None
    unit: Optional[str] = None
    notes: Optional[str] = None


class RFQRead(CamelModel):
    id: uuid.UUID
    manufacturer_id: uuid.UUID
    raw_text: str
    input_channel: InputChannel
    parsed: RFQParsedRead
    parse_confidence: Optional[float] = None
    status: RFQStatus
    pool_id: Optional[uuid.UUID] = None
    client_generated_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, rfq) -> "RFQRead":
        return cls(
            id=rfq.id,
            manufacturer_id=rfq.manufacturer_id,
            raw_text=rfq.raw_text,
            input_channel=rfq.input_channel,
            parsed=RFQParsedRead(
                material=rfq.parsed_material,
                matched_catalog_item_id=rfq.catalog_item_id,
                quantity=rfq.parsed_quantity,
                unit=rfq.parsed_unit,
                notes=rfq.parsed_notes,
            ),
            parse_confidence=rfq.parse_confidence,
            status=rfq.status,
            pool_id=rfq.pool_id,
            client_generated_id=rfq.client_generated_id,
            created_at=rfq.created_at,
            updated_at=rfq.updated_at,
        )
