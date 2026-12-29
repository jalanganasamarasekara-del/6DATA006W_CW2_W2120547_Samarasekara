"""Pure, unit-testable grounding/validation helpers for the LLM summarisation task (Phase 4.2)."""
import json
import re

from jsonschema import Draft7Validator

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "key_findings": {
            "type": "array",
            "minItems": 1,
            "maxItems": 5,
            "items": {"type": "string", "minLength": 5},
        },
        "evidence_fields": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "recommended_action": {"type": "string", "minLength": 5, "maxLength": 300},
    },
    "required": ["key_findings", "evidence_fields", "recommended_action"],
    "additionalProperties": False,
}

FACT_FIELDS = [
    "record_count",
    "mean_price",
    "min_price",
    "max_price",
    "mean_satisfaction",
    "purchase_intent_rate_pct",
]
RECORD_FIELDS = ["category", "brand", "primary_metric", "secondary_metric", "target_label"]
ALLOWED_EVIDENCE_FIELDS = set(FACT_FIELDS) | set(RECORD_FIELDS)
ALWAYS_ALLOWED_NUMBERS = {1.0, 5.0, 100.0}  # scale constants: '1-5 scale', '100 %'
QUOTE_CHARS = ('"', "\u201c", "\u201d")


def build_summary_context(rec):
    """Truthful sentence built ONLY from native fields (matches the Spark Silver column)."""
    return (
        f"Product {rec['product_id']} is a {rec['brand']} {rec['category']} priced at "
        f"{float(rec['primary_metric']):.2f} (currency units as published). "
        f"Customer satisfaction is {int(rec['secondary_metric'])} out of 5 and purchase "
        f"intention is {'yes' if int(rec['target_label']) == 1 else 'no'}."
    )


def build_facts(records):
    prices = [float(r["primary_metric"]) for r in records]
    sats = [float(r["secondary_metric"]) for r in records]
    intents = [int(r["target_label"]) for r in records]
    n = len(records)
    return {
        "record_count": n,
        "mean_price": round(sum(prices) / n, 2),
        "min_price": round(min(prices), 2),
        "max_price": round(max(prices), 2),
        "mean_satisfaction": round(sum(sats) / n, 2),
        "purchase_intent_rate_pct": round(100 * sum(intents) / n, 1),
    }


def _allowed_numbers(facts, records):
    nums = set(ALWAYS_ALLOWED_NUMBERS)
    nums.update(float(v) for v in facts.values())

    for r in records:
        for f in ("primary_metric", "secondary_metric", "target_label"):
            nums.add(float(r[f]))

        # Product IDs are supplied source data too.
        # Allow numeric portions of IDs if the model mentions them.
        product_id = str(r.get("product_id", ""))
        for token in re.findall(r"\d+(?:\.\d+)?", product_id):
            nums.add(float(token))

    return nums


def validate_output(output, facts, records):
    """Return a list of problems ([] = output is valid and grounded)."""
    problems = [e.message for e in Draft7Validator(OUTPUT_SCHEMA).iter_errors(output)]
    if problems:
        return problems
    unknown = [f for f in output["evidence_fields"] if f not in ALLOWED_EVIDENCE_FIELDS]
    if unknown:
        problems.append(f"evidence_fields not in the supplied data: {unknown}")
    text = " ".join(output["key_findings"]) + " " + output["recommended_action"]
    if any(q in text for q in QUOTE_CHARS):
        problems.append("contains quotation marks: possible invented customer quotation")
    allowed = _allowed_numbers(facts, records)
    for token in re.findall(r"-?\d+(?:\.\d+)?", text):
        value = float(token)
        if not any(abs(value - a) <= 0.011 for a in allowed):
            problems.append(f"number {token} is not present in the supplied data")
    return problems


def parse_json_text(text):
    """Tolerate ```json fences around a JSON object."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)
