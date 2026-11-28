"""
NLP parser for RFQ free-text input (English / Swahili / Sheng).

Uses Azure OpenAI when configured. When it is not configured (local dev, CI) a
deterministic keyword matcher is used instead, so the flow still works end to end.
"""
import asyncio
import difflib
import json
import logging
import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.repositories import catalog_repository
from app.utils.exceptions import ParseFailedError

logger = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.35
UNITS = {"SHEET", "PIECE", "KG", "BAG", "METER", "LITRE"}

SWAHILI_NUMBERS = {
    "moja": 1, "mbili": 2, "tatu": 3, "nne": 4, "tano": 5, "sita": 6, "saba": 7, "nane": 8,
    "tisa": 9, "kumi": 10, "ishirini": 20, "thelathini": 30, "arobaini": 40, "hamsini": 50,
    "sitini": 60, "sabini": 70, "themanini": 80, "tisini": 90, "mia": 100,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "twenty": 20, "fifty": 50, "hundred": 100,
}
# Swahili / informal terms → English keywords found in catalog names
SYNONYMS = {
    "mabati": "iron sheets", "bati": "iron sheets", "mbao": "timber", "saruji": "cement",
    "simiti": "cement", "misumari": "nails", "msumari": "nails", "rangi": "paint",
    "chuma": "steel", "nondo": "steel bar", "magunia": "bags", "gunia": "bags",
    "waya": "wire", "thinner": "thinner", "angle": "angle bar",
}
UNIT_WORDS = {
    "kg": "KG", "kgs": "KG", "kilo": "KG", "kilos": "KG", "sheet": "SHEET", "sheets": "SHEET",
    "bag": "BAG", "bags": "BAG", "gunia": "BAG", "magunia": "BAG", "piece": "PIECE", "pieces": "PIECE",
    "pcs": "PIECE", "m": "METER", "meter": "METER", "meters": "METER", "metres": "METER",
    "litre": "LITRE", "litres": "LITRE", "liters": "LITRE", "l": "LITRE",
}


def _azure_configured() -> bool:
    return bool(settings.AZURE_OPENAI_API_KEY and settings.AZURE_OPENAI_ENDPOINT)


async def parse(db: AsyncSession, raw_text: str) -> dict:
    rows, _ = await catalog_repository.get_list(db, page=1, page_size=100)
    items = [i for i, _s in rows]
    if not items:
        raise ParseFailedError("The catalog is empty — no materials to match against.")
    if _azure_configured():
        return await _parse_with_azure(raw_text, items)
    return _parse_locally(raw_text, items)


# ---------------------------------------------------------------------------
# Azure OpenAI
# ---------------------------------------------------------------------------
async def _parse_with_azure(raw_text: str, items) -> dict:
    from openai import AzureOpenAI

    by_id = {str(i.id): i for i in items}
    catalog_context = "\n".join(
        f'- id: {i.id} | name: "{i.name}" | category: {i.category.value} | unit: {i.unit.value}' for i in items
    )
    system_prompt = f"""You are a procurement assistant for a Kenyan B2B marketplace called ProcuLink.
Manufacturers (jua kali fabricators) submit material requests in English or Swahili.
Parse the request and match it to the best item in the catalog.

CATALOG (available items):
{catalog_context}

Return ONLY valid JSON with this exact structure:
{{
  "material": "<extracted material name in English>",
  "matched_catalog_item_id": "<UUID from catalog or null>",
  "matched_catalog_item_name": "<name from catalog or null>",
  "quantity": <integer or null>,
  "unit": "<one of: SHEET, PIECE, KG, BAG, METER, LITRE, or null>",
  "notes": "<extra details like gauge, thickness, delivery location/date, other items, or null>",
  "confidence": <float 0.0-1.0>,
  "alternatives": [
    {{"catalog_item_id": "<UUID>", "catalog_item_name": "<name>", "confidence": <float>}}
  ]
}}

Rules:
- "Nahitaji" means "I need" in Swahili
- "mabati" = iron/steel sheets, "mbao" = timber/planks, "saruji" = cement, "misumari" = nails
- Extract numeric quantities (e.g. "sita" = 6, "nne" = 4)
- confidence = 0.0 if no catalog match, 1.0 if exact match
- Return up to 3 alternatives (excluding the main match) sorted by confidence descending"""

    def _call():
        client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            timeout=20,
        )
        return client.chat.completions.create(
            model=settings.AZURE_OPENAI_CHAT_DEPLOYMENT,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Parse this material request: {raw_text}"},
            ],
            temperature=0.1,
            max_tokens=600,
            response_format={"type": "json_object"},
        )

    try:
        response = await asyncio.to_thread(_call)
        parsed = json.loads(response.choices[0].message.content)
    except json.JSONDecodeError:
        raise ParseFailedError("AI returned malformed JSON. Please try again.")
    except Exception as e:  # network / auth / quota
        logger.warning("Azure OpenAI parse failed, falling back to local matcher: %s", e)
        return _parse_locally(raw_text, items)

    confidence = float(parsed.get("confidence") or 0.0)
    matched_id = str(parsed.get("matched_catalog_item_id") or "")
    match = by_id.get(matched_id)  # discard hallucinated ids
    if confidence < MIN_CONFIDENCE or not match:
        raise ParseFailedError()

    alternatives = []
    for alt in parsed.get("alternatives") or []:
        alt_item = by_id.get(str(alt.get("catalog_item_id")))
        if alt_item and alt_item.id != match.id:
            alternatives.append({
                "catalog_item_id": alt_item.id, "catalog_item_name": alt_item.name,
                "confidence": float(alt.get("confidence") or 0),
            })
    unit = (parsed.get("unit") or "").upper()
    return _result(
        material=parsed.get("material") or match.name, match=match, quantity=parsed.get("quantity"),
        unit=unit if unit in UNITS else match.unit.value, notes=parsed.get("notes"),
        confidence=confidence, alternatives=alternatives[:3],
    )


# ---------------------------------------------------------------------------
# Local fallback
# ---------------------------------------------------------------------------
_STOP = {"i", "need", "want", "nahitaji", "na", "ya", "kwa", "of", "the", "a", "and", "for", "to", "some",
         "please", "deliver", "by", "in", "at", "job", "nzito", "mm", "x"}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def _extract_quantity(text: str) -> tuple[int | None, str | None]:
    lowered = text.lower()
    m = re.search(r"(\d[\d,]*)\s*(kgs?|kilos?|sheets?|bags?|pieces?|pcs|meters?|metres?|m|litres?|liters?|l)?\b", lowered)
    if m:
        qty = int(m.group(1).replace(",", ""))
        return qty, UNIT_WORDS.get(m.group(2) or "")
    for word in _tokens(lowered):
        if word in SWAHILI_NUMBERS:
            return SWAHILI_NUMBERS[word], None
    return None, None


def _parse_locally(raw_text: str, items) -> dict:
    words = [w for w in _tokens(raw_text) if w not in _STOP]
    expanded = " ".join(SYNONYMS.get(w, w) for w in words)
    query = set(_tokens(expanded))
    if not query:
        raise ParseFailedError()

    scored = []
    for item in items:
        name_tokens = set(_tokens(item.name))
        overlap = 0.0
        for q in query:
            if q in name_tokens:
                overlap += 1
            elif any(difflib.SequenceMatcher(None, q, n).ratio() > 0.85 for n in name_tokens):
                overlap += 0.8
            elif any(n.startswith(q) or q.startswith(n) for n in name_tokens if len(n) > 3 and len(q) > 3):
                overlap += 0.6
        score = overlap / max(len(name_tokens), 1) * 0.6 + overlap / max(len(query), 1) * 0.4
        scored.append((min(score * 1.3, 0.95), item))
    scored.sort(key=lambda s: s[0], reverse=True)

    confidence, match = scored[0]
    if confidence < MIN_CONFIDENCE:
        raise ParseFailedError()

    qty, unit = _extract_quantity(raw_text)
    alternatives = [
        {"catalog_item_id": i.id, "catalog_item_name": i.name, "confidence": round(c, 2)}
        for c, i in scored[1:4] if c >= 0.2
    ]
    return _result(
        material=match.name, match=match, quantity=qty, unit=unit or match.unit.value,
        notes=None, confidence=round(confidence, 2), alternatives=alternatives,
    )


def _result(material, match, quantity, unit, notes, confidence, alternatives) -> dict:
    try:
        quantity = int(quantity) if quantity is not None else None
    except (TypeError, ValueError):
        quantity = None
    return {
        "parsed": {
            "material": material,
            "matched_catalog_item_id": match.id,
            "matched_catalog_item_name": match.name,
            "quantity": quantity,
            "unit": unit,
            "notes": notes,
        },
        "parse_confidence": confidence,
        "alternative_matches": alternatives,
    }
