
"""Deterministic refund/return policy.
LLM output cannot override these rules.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

# Sample catalogue used by seed data and demo fallbacks.
SAMPLE_ORDERS = {
    "ORD-10021": {
        "product_name": "Aurora Wireless Headphones",
        "category": "electronics",
        "purchase_date": date(2026, 10, 10),
    },
    "ORD-10022": {
        "product_name": "Cedar Linen Shirt",
        "category": "apparel",
        "purchase_date": date(2026, 10, 18),
    },
    "ORD-10023": {
        "product_name": "Nimbus Coffee Maker",
        "category": "home",
        "purchase_date": date(2026, 10, 12),
    },
    "ORD-10024": {
        "product_name": "Harvest Berry Mix",
        "category": "perishable",
        "purchase_date": date(2026, 10, 18),
    },
    "ORD-10025": {
        "product_name": "Studio Photo Pack (digital)",
        "category": "digital",
        "purchase_date": date(2026, 10, 1),
    },
    "ORD-10026": {
        "product_name": "Marble Desk Lamp",
        "category": "home",
        "purchase_date": date(2025, 12, 1),
    },
}

POLICY = {
    "electronics": {"return_days": 30, "eligible": True, "image_required": True},
    "apparel": {"return_days": 14, "eligible": True, "image_required": True},
    "home": {"return_days": 30, "eligible": True, "image_required": True},
    "beauty": {"return_days": 14, "eligible": True, "image_required": True},
    "perishable": {"return_days": 0, "eligible": False, "image_required": False},
    "digital": {"return_days": 0, "eligible": False, "image_required": False},
}

ALLOWED_RESOLUTIONS = {"refund", "replacement", "store_credit"}

REQUIRED_FIELDS = (
    "product_name",
    "order_id",
    "purchase_date",
    "category",
    "defect_description",
    "requested_resolution",
)


def evaluate_policy(
    claim: dict[str, Any],
    *,
    has_image: bool,
    vision: dict[str, Any] | None,
    today: date | None = None,
) -> dict[str, Any]:
    today = today or date.today()

    checks: list[dict[str, Any]] = []
    failed: list[str] = []
    missing: list[str] = []
    escalate_reasons: list[str] = []
    missing_evidence: list[str] = []

    # 1. Validate required claim information.
    for field in REQUIRED_FIELDS:
        value = claim.get(field)
        ok = value not in (None, "", [])

        checks.append({
            "rule": f"required_{field}",
            "passed": ok,
            "detail": str(value) if ok else "missing",
        })

        if not ok:
            missing.append(field)

    # 2. Validate product category.
    category = (claim.get("category") or "").lower().strip()
    cat_policy = POLICY.get(category)

    if category and not cat_policy:
        checks.append({
            "rule": "known_category",
            "passed": False,
            "detail": category,
        })
        failed.append("unknown_category")

    elif cat_policy:
        eligible = bool(cat_policy["eligible"])

        checks.append({
            "rule": "category_eligible",
            "passed": eligible,
            "detail": f"{category} eligible={eligible}",
        })

        if not eligible:
            failed.append("ineligible_category")

    # 3. Validate purchase date and return window.
    purchase_date = claim.get("purchase_date")

    if isinstance(purchase_date, str) and purchase_date:
        try:
            purchase_date = date.fromisoformat(purchase_date)
        except ValueError:
            purchase_date = None

            failed.append("invalid_purchase_date")

            checks.append({
                "rule": "purchase_date_parse",
                "passed": False,
                "detail": claim.get("purchase_date"),
            })

    if cat_policy and purchase_date:
        window = timedelta(days=int(cat_policy["return_days"]))
        in_window = purchase_date + window >= today

        checks.append({
            "rule": "return_window",
            "passed": in_window,
            "detail": (
                f"purchased {purchase_date}, "
                f"window {cat_policy['return_days']} days"
            ),
        })

        if not in_window:
            failed.append("outside_return_window")

    # 4. Validate requested resolution.
    resolution = (
        claim.get("requested_resolution") or ""
    ).lower().strip()

    if resolution:
        allowed = resolution in ALLOWED_RESOLUTIONS

        checks.append({
            "rule": "allowed_resolution",
            "passed": allowed,
            "detail": resolution,
        })

        if not allowed:
            failed.append("unsupported_resolution")

    # 5. Distinguish missing evidence from insufficient evidence.
    if cat_policy and cat_policy.get("image_required"):

        if not has_image:
            missing_evidence.append("missing_image_evidence")

            checks.append({
                "rule": "image_required",
                "passed": False,
                "detail": "customer has not uploaded an image yet",
            })

        else:
            checks.append({
                "rule": "image_required",
                "passed": True,
                "detail": "image uploaded",
            })

            # An uploaded image must also have a valid vision result.
            if not vision:
                escalate_reasons.append("vision_analysis_unavailable")

                checks.append({
                    "rule": "vision_analysis",
                    "passed": False,
                    "detail": "vision analysis unavailable",
                })

            else:
                usable = vision.get("usable_as_evidence")
                defect_visible = vision.get("defect_visible")
                vision_uncertain = vision.get("uncertain") is True

                try:
                    vision_conf = float(vision.get("confidence") or 0)
                except (TypeError, ValueError):
                    vision_conf = 0.0

                if usable is not True or vision_uncertain:
                    escalate_reasons.append("uncertain_image_evidence")

                    checks.append({
                        "rule": "vision_usable",
                        "passed": False,
                        "detail": "image is not reliable evidence",
                    })

                elif defect_visible is not True:
                    escalate_reasons.append("no_visible_defect")

                    checks.append({
                        "rule": "vision_defect",
                        "passed": False,
                        "detail": "defect not clearly visible",
                    })

                else:
                    checks.append({
                        "rule": "vision_usable",
                        "passed": True,
                        "detail": f"confidence={vision_conf}",
                    })

    # 6. Return structured results for the service and decision engine.
    return {
        "checks": checks,
        "failed_rules": failed,
        "missing_fields": missing,
        "missing_evidence": missing_evidence,
        "escalate_reasons": escalate_reasons,
        "policy_version": "sample-v1",
        "category_policy": cat_policy,
    }
