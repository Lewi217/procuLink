"""
Response helpers that produce the standard envelope from docs/backend.md:

    { "success": true, "data": ..., "meta": {...}, "error": null }

All payloads are serialised with camelCase keys (see `CamelModel`).
"""
import math
from typing import Any, Optional

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """Base schema: camelCase on the wire, snake_case in Python. Accepts either on input."""
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


def ok(data: Any = None, meta: Optional[dict] = None, message: Optional[str] = None) -> dict:
    body = {
        "success": True,
        "data": jsonable_encoder(data, by_alias=True) if data is not None else {},
        "meta": meta or {},
        "error": None,
    }
    if message:
        body["message"] = message
    return body


def paginated(items: list, total: int, page: int, page_size: int) -> dict:
    return ok(
        data=items,
        meta={
            "page": page,
            "pageSize": page_size,
            "totalItems": total,
            "totalPages": math.ceil(total / page_size) if total and page_size else 0,
        },
    )
