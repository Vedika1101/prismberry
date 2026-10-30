
from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any

import httpx

from app.config import settings
from app.services.policy import SAMPLE_ORDERS


EXTRACT_KEYS = (
    "product_name",
    "order_id",
    "purchase_date",
    "category",
    "defect_description",
    "requested_resolution",
)

VALID_CATEGORIES = {
    "electronics",
    "apparel",
    "home",
    "beauty",
    "perishable",
    "digital",
}

VALID_RESOLUTIONS = {
    "refund",
    "replacement",
    "store_credit",
}

SYSTEM_PROMPT = """You are a claims intake assistant for an e-commerce refund system.

Extract structured claim fields from the conversation. Never decide whether
a claim should be approved or rejected.

Return one JSON object with these keys:
product_name, order_id, purchase_date (YYYY-MM-DD or null), category
(electronics|apparel|home|beauty|perishable|digital or null),
defect_description, requested_resolution
(refund|replacement|store_credit or null), assistant_reply,
confidence (0-1), missing_fields (array of keys still unknown).

Do not invent information. Preserve previously known fields unless the
customer explicitly corrects them. Ask only for the most important missing
field. Be concise.
"""


def _parse_date(value: Any) -> str | None:
    """Convert supported date formats into YYYY-MM-DD."""
    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    formats = (
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d %Y",
        "%b %d %Y",
        "%d-%m-%Y",
        "%d/%m/%Y",
    )

    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue

    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def _normalise_field(key: str, value: Any) -> Any:
    """Validate and normalise an extracted claim field."""
    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    if key == "purchase_date":
        return _parse_date(value)

    if key == "order_id":
        return value.upper()

    if key == "category":
        category = value.lower()

        return category if category in VALID_CATEGORIES else None

    if key == "requested_resolution":
        resolution = value.lower().replace(" ", "_")

        return (
            resolution
            if resolution in VALID_RESOLUTIONS
            else None
        )

    if key == "product_name":
        return value[:150]

    if key == "defect_description":
        return value[:400]

    return None


def _merge(
    current: dict[str, Any],
    incoming: dict[str, Any],
) -> dict[str, Any]:
    """Merge validated incoming fields with previously known fields."""
    merged = dict(current)

    for key in EXTRACT_KEYS:
        value = _normalise_field(key, incoming.get(key))

        if value is not None:
            merged[key] = value

    if incoming.get("confidence") is not None:
        try:
            confidence = float(incoming["confidence"])
            merged["confidence"] = max(0.0, min(1.0, confidence))
        except (TypeError, ValueError):
            pass

    return merged


def _missing_fields(fields: dict[str, Any]) -> list[str]:
    return [
        key
        for key in EXTRACT_KEYS
        if fields.get(key) in (None, "", [])
    ]


def fallback_extract(
    text: str,
    current: dict[str, Any],
) -> dict[str, Any]:
    """Basic demo extraction used when the LLM is unavailable."""
    extracted: dict[str, Any] = {}

    order = re.search(r"\bORD-\d{4,}\b", text, re.I)

    if order:
        order_id = order.group(0).upper()
        extracted["order_id"] = order_id

        sample = SAMPLE_ORDERS.get(order_id)

        if sample:
            extracted.update(
                {
                    "product_name": sample["product_name"],
                    "category": sample["category"],
                    "purchase_date": sample["purchase_date"].isoformat(),
                }
            )

    # Support common numeric and written date formats.
    date_patterns = (
        r"\b20\d{2}-\d{2}-\d{2}\b",
        r"\b\d{1,2}\s+[A-Za-z]+\s+20\d{2}\b",
        r"\b[A-Za-z]+\s+\d{1,2},?\s+20\d{2}\b",
        r"\b\d{1,2}[/-]\d{1,2}[/-]20\d{2}\b",
    )

    for pattern in date_patterns:
        date_match = re.search(pattern, text)

        if date_match:
            parsed_date = _parse_date(date_match.group(0))

            if parsed_date:
                extracted["purchase_date"] = parsed_date
                break

    lower = text.lower()

    for category in VALID_CATEGORIES:
        if re.search(rf"\b{re.escape(category)}\b", lower):
            extracted["category"] = category
            break

    if "store credit" in lower or "store_credit" in lower:
        extracted["requested_resolution"] = "store_credit"
    elif "replacement" in lower:
        extracted["requested_resolution"] = "replacement"
    elif "refund" in lower:
        extracted["requested_resolution"] = "refund"

    defect_words = (
        "crack", "broken", "defect", "damaged", "stain",
        "leak", "dead", "scratch", "torn", "warm",
        "spoiled", "issue", "problem", "arrived", "corrupt",
    )

    if any(word in lower for word in defect_words):
        extracted["defect_description"] = text.strip()[:400]

    product = re.search(
        r"(?:product|item|bought|ordered)\s+"
        r"(?:is\s+|called\s+)?([A-Za-z0-9][\w\s-]{2,40})",
        text,
        re.I,
    )

    if product and "product_name" not in extracted:
        extracted["product_name"] = product.group(1).strip()

    merged = _merge(current, extracted)
    missing = _missing_fields(merged)

    questions = {
        "order_id": "What is your order ID? Demo orders look like ORD-10021.",
        "product_name": "Which product is this claim for?",
        "purchase_date": "What was the purchase date?",
        "category": (
            "Which category is it: electronics, apparel, home, "
            "beauty, perishable, or digital?"
        ),
        "defect_description": "Please describe the defect or issue.",
        "requested_resolution": (
            "Would you like a refund, replacement, or store credit?"
        ),
    }

    if missing:
        reply = questions[missing[0]]

        if extracted:
            reply = "Thanks, I captured that. " + reply
    else:
        reply = (
            "I have the claim details. Please upload a clear photo "
            "of the defect if you have not already."
        )

    merged["assistant_reply"] = reply
    merged["missing_fields"] = missing
    merged["confidence"] = 0.55 if missing else 0.7
    merged["source"] = "demo_fallback"

    return merged


def _extract_interaction_text(
    response_data: dict[str, Any],
) -> str:
    """Extract text from Gemini Interactions API output steps."""
    texts: list[str] = []

    for step in response_data.get("steps", []):
        if step.get("type") != "model_output":
            continue

        for item in step.get("content", []):
            if item.get("type") == "text" and item.get("text"):
                texts.append(item["text"])

    if not texts:
        raise ValueError("Gemini returned no text output.")

    return "\n".join(texts).strip()


def _parse_extraction(text: str) -> dict[str, Any]:
    """Parse and validate the model's JSON response."""
    cleaned = text.strip()

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()

        if lines and lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        cleaned = "\n".join(lines).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end <= start:
        raise ValueError("Gemini did not return a JSON object.")

    incoming = json.loads(cleaned[start:end + 1])

    if not isinstance(incoming, dict):
        raise ValueError("Gemini returned an invalid JSON object.")

    if "confidence" in incoming:
        try:
            confidence = float(incoming["confidence"])
        except (TypeError, ValueError):
            confidence = 0.0

        incoming["confidence"] = max(0.0, min(1.0, confidence))

    if "missing_fields" in incoming:
        if not isinstance(incoming["missing_fields"], list):
            incoming["missing_fields"] = []

    if "assistant_reply" in incoming:
        if not isinstance(incoming["assistant_reply"], str):
            incoming["assistant_reply"] = ""

    return incoming


async def extract_claim(
    history: list[dict[str, str]],
    current: dict[str, Any],
) -> dict[str, Any]:
    """Extract claim fields through Gemini, with a safe demo fallback."""
    last = history[-1]["content"] if history else ""

    if not settings.llm_api_key:
        return fallback_extract(last, current)

    conversation = "\n".join(
        f"{'Assistant' if msg['role'] == 'assistant' else 'Customer'}: "
        f"{msg['content']}"
        for msg in history[-12:]
    )

    prompt = (
        SYSTEM_PROMPT
        + "\nKnown fields so far: "
        + json.dumps(current, ensure_ascii=False)
        + "\nConversation:\n"
        + conversation
        + "\nReturn the complete updated claim fields as one JSON object. "
        + "Use null for unknown fields. Do not invent order details. "
        + "Confidence must be between 0 and 1."
    )

    payload = {
        "model": settings.llm_model,
        "input": prompt,
    }

    headers = {
        "x-goog-api-key": settings.llm_api_key,
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                settings.llm_api_url,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()

        incoming = _parse_extraction(
            _extract_interaction_text(response.json())
        )

        merged = _merge(current, incoming)

        # Validate dates before calculating missing fields.
        if merged.get("purchase_date"):
            merged["purchase_date"] = _parse_date(
                str(merged["purchase_date"])
            )

        merged["missing_fields"] = _missing_fields(merged)

        merged["assistant_reply"] = (
            incoming.get("assistant_reply")
            or fallback_extract(last, merged)["assistant_reply"]
        )

        merged.setdefault("confidence", 0.0)
        merged["source"] = "llm"

        return merged

    except Exception as exc:
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)
        detail = (
            getattr(response, "text", "")
            if response is not None
            else str(exc)
        )

        detail = detail.replace(
            settings.llm_api_key,
            "[REDACTED]",
        )

        print(
            f"Gemini claim extraction failed: "
            f"{type(exc).__name__}; status={status_code}; "
            f"detail={detail[:500]}",
            flush=True,
        )

        result = fallback_extract(last, current)
        result["source"] = "demo_fallback_after_llm_error"

        return result
