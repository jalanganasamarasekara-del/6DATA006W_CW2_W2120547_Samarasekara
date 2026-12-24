import pytest

from content_safety import is_blocked
from llm_guardrails import build_facts, build_summary_context, parse_json_text, validate_output

RECORDS = [
    {"product_id": "1", "category": "Smartphones", "brand": "Samsung",
     "primary_metric": 500.0, "secondary_metric": 4, "target_label": 1},
    {"product_id": "2", "category": "Smartphones", "brand": "Apple",
     "primary_metric": 700.0, "secondary_metric": 2, "target_label": 0},
]
FACTS = build_facts(RECORDS)


def good():
    return {
        "key_findings": ["Mean price is 600.0 across 2 records.", "Mean satisfaction is 3.0."],
        "evidence_fields": ["mean_price", "record_count", "mean_satisfaction"],
        "recommended_action": "Review pricing for the lower-rated product.",
    }


def test_summary_context_uses_only_native_fields():
    s = build_summary_context(RECORDS[0])
    assert "Samsung" in s and "500.00" in s and "4 out of 5" in s and "intention is yes" in s


def test_facts_are_correct():
    assert FACTS["record_count"] == 2
    assert FACTS["mean_price"] == 600.0
    assert FACTS["purchase_intent_rate_pct"] == 50.0


def test_valid_output_passes():
    assert validate_output(good(), FACTS, RECORDS) == []


def test_missing_key_fails_schema():
    bad = good()
    del bad["recommended_action"]
    assert validate_output(bad, FACTS, RECORDS)


def test_extra_key_fails_schema():
    bad = good()
    bad["reviews"] = ["great"]
    assert validate_output(bad, FACTS, RECORDS)


def test_invented_evidence_field_is_rejected():
    bad = good()
    bad["evidence_fields"] = ["customer_review_text"]
    assert any("evidence_fields" in p for p in validate_output(bad, FACTS, RECORDS))


def test_invented_number_is_rejected():
    bad = good()
    bad["key_findings"] = ["Mean price is 999.0 across 2 records."]
    assert any("999.0" in p for p in validate_output(bad, FACTS, RECORDS))


def test_quotation_is_rejected():
    bad = good()
    bad["key_findings"] = ['One customer said "this phone is amazing".']
    assert any("quotation" in p for p in validate_output(bad, FACTS, RECORDS))


def test_parse_json_text_handles_fences():
    assert parse_json_text('```json\n{"a": 1}\n```') == {"a": 1}


@pytest.mark.parametrize(
    "sev,expected",
    [({"Hate": 0, "Violence": 0}, False), ({"Hate": 2, "Violence": 0}, True), ({"Sexual": 6}, True)],
)
def test_is_blocked(sev, expected):
    assert is_blocked(sev) is expected
