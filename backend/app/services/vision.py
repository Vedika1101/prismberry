from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import httpx

from app.config import settings


VISION_PROMPT = """Analyze this product photo for a refund or defect claim.

Return ONLY a valid JSON object with these keys:
- defect_visible: boolean
- usable_as_evidence: boolean
- uncertain: boolean
- observed_defects: array of short strings
- quality_notes: string
- confidence: number between 0 and 1

Analyze the actual image pixels. Do not infer defects from the filename.
Describe only visible evidence. If the image is blurry, dark, unclear,
or not a product, set uncertain to true and usable_as_evidence to false.
If you cannot confidently identify a defect, say so.
Do not make the refund decision; the application's policy engine handles it.
"""


def fallback_vision(filename: str) -> dict[str, Any]:
    name = filename.lower()

    if any(token in name for token in ("blur", "dark", "unclear", "far")):
        return {
            "defect_visible": False,
            "usable_as_evidence": False,
            "uncertain": True,
            "observed_defects": [],
            "quality_notes": "Demo fallback: filename suggests poor image quality.",
            "confidence": 0.28,
            "source": "demo_fallback",
        }

    if any(token in name for token in (
        "crack", "break", "stain", "leak", "defect", "damage", "scratch"
    )):
        return {
            "defect_visible": True,
            "usable_as_evidence": True,
            "uncertain": False,
            "observed_defects": [
                "Possible surface damage; not visually verified."
            ],
            "quality_notes": "Demo fallback only; image was not analysed by the model.",
            "confidence": 0.0,
            "source": "demo_fallback",
        }

    return {
        "defect_visible": False,
        "usable_as_evidence": False,
        "uncertain": True,
        "observed_defects": [],
        "quality_notes": "Image analysis unavailable; manual review is required.",
        "confidence": 0.0,
        "source": "demo_fallback",
    }


def _extract_text(response_data: dict[str, Any]) -> str:
    texts = []

    for step in response_data.get("steps", []):
        if step.get("type") != "model_output":
            continue

        for item in step.get("content", []):
            if item.get("type") == "text" and item.get("text"):
                texts.append(item["text"])

    if not texts:
        raise ValueError("Gemini returned no text output.")

    return "\n".join(texts).strip()


def _parse_json(text: str) -> dict[str, Any]:
    # Accept plain JSON, or JSON surrounded by Markdown fences.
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

    data = json.loads(cleaned[start:end + 1])

    required = {
        "defect_visible": bool,
        "usable_as_evidence": bool,
        "uncertain": bool,
        "observed_defects": list,
        "quality_notes": str,
        "confidence": (int, float),
    }

    for key, expected_type in required.items():
        if key not in data or not isinstance(data[key], expected_type):
            raise ValueError(f"Gemini returned an invalid field: {key}")

    data["confidence"] = max(0.0, min(1.0, float(data["confidence"])))
    data["observed_defects"] = [
        str(item) for item in data["observed_defects"]
    ]

    return data


async def analyze_image(
    path: Path,
    filename: str,
    claim_context: str,
) -> dict[str, Any]:
    if not settings.vision_api_key:
        return fallback_vision(filename)

    suffix = filename.lower()
    if suffix.endswith(".png"):
        mime = "image/png"
    elif suffix.endswith(".webp"):
        mime = "image/webp"
    elif suffix.endswith((".jpg", ".jpeg")):
        mime = "image/jpeg"
    else:
        result = fallback_vision(filename)
        result["source"] = "demo_fallback_unsupported_image_type"
        result["quality_notes"] = (
            "Unsupported image type; manual review is required."
        )
        return result

    image_b64 = base64.b64encode(path.read_bytes()).decode("utf-8")

    payload = {
        "model": settings.vision_model,
        "input": [
            {
                "type": "text",
                "text": (
                    VISION_PROMPT
                    + "\nClaim context: "
                    + claim_context
                ),
            },
            {
                "type": "image",
                "data": image_b64,
                "mime_type": mime,
            },
        ],
    }

    headers = {
        "x-goog-api-key": settings.vision_api_key,
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                settings.vision_api_url,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()

        data = _parse_json(_extract_text(response.json()))
        data["source"] = "vision_api"
        return data

    except Exception as exc:
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", None)
        detail = (
            getattr(response, "text", "")
            if response is not None
            else str(exc)
        )

        detail = detail.replace(settings.vision_api_key, "[REDACTED]")

        print(
            f"Gemini vision request failed: {type(exc).__name__}; "
            f"status={status}; detail={detail[:500]}",
            flush=True,
        )

        result = fallback_vision(filename)
        result["source"] = "demo_fallback_after_vision_error"
        result["quality_notes"] = (
            "Gemini image analysis failed; manual review is required."
        )
        return result
