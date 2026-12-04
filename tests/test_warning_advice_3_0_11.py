"""3.0.11: suggested fixes and explanations on warnings (mirrors the managed engine).

A warning flags a value for review; it never rejects the record. On the
banking starter's large-payment review flag (a warning-severity `max` rule)
the old advice was "Decrease the value to stay within the maximum", which on
an AML review threshold reads as advice to split a payment. So on a warning
every rule type outside KEEP_ADVICE_ON_WARNING gets one fixed sentence, and
the explanation says the rule only flags. Error-severity advice never pushes
a value up or down or adjusts figures to fit, and no advice quotes contract
content.
"""
import pytest

from opendqv.api.deps import _add_suggested_fixes
from opendqv.core.explainer import (
    KEEP_ADVICE_ON_WARNING,
    WARNING_EXPLANATION,
    WARNING_FIX,
    explain_rule,
    quick_fix,
)
from opendqv.core.rule_parser import RULE_TYPES, Rule
from opendqv.core.validator import validate_batch, validate_record

SENTENCE = (
    "This is a warning, not a rejection. Check the value: if it is wrong, "
    "correct it at the source; if it is right, see the rule's message for "
    "what to review."
)
EXPLANATION_SENTENCE = (
    "This rule is a warning: it flags the value for review and does not, "
    "on its own, reject the record."
)
KEEP_LIST = {
    "regex", "date_format", "lookup", "conditional_lookup", "allowed_values",
    "not_empty", "not_empty_string", "checksum", "required_if",
}
BANNED = ("Increase the value", "Decrease the value", "Adjust the value",
          "Adjust the date", "Set a value within")
ERROR_ADVICE = {
    "min": "The value is below the minimum this rule allows. Check it and correct it at the source.",
    "max": "The value is above the maximum this rule allows. Check it and correct it at the source.",
    "range": "The value is outside the range this rule allows. Check it and correct it at the source.",
    "compare": "The values do not satisfy the comparison in the error message. Check which is wrong and correct it at the source.",
    "cross_field_range": "The value is outside the related field's range. Check which value is wrong and correct it at the source.",
    "field_sum": "The values do not add up to the total. Check which value is wrong and correct it at the source.",
    "ratio_check": "The values do not meet the expected ratio. Check which value is wrong and correct it at the source.",
    "date_diff": "The time between the dates is outside the allowed window. Check which date is wrong and correct it at the source.",
}
# A severity of None means the rule declares none: absent means error.
SEVERITIES = ("warning", "error", None)
ALL_TYPES = sorted(RULE_TYPES | {"unique"})

# Enough of each rule type for explain_rule to render it. A type missing here
# still runs (model_construct), so a type added later is covered by default.
_PARAMS = {
    "regex": {"pattern": "^[A-Z]{3}$"},
    "min": {"min": 1}, "max": {"max": 10}, "range": {"min": 1, "max": 10},
    "min_length": {"min_length": 2}, "max_length": {"max_length": 5},
    "date_format": {"format": "%Y-%m-%d"},
    "compare": {"compare_to": "other", "compare_op": "lt"},
    "required_if": {"required_if": {"field": "kind", "value": "x"}},
    "forbidden_if": {"forbidden_if": {"field": "kind", "value": "x"}},
    "allowed_values": {"allowed_values": ["a", "b"]},
    "forbidden_values": {"forbidden_values": ["n/a"]},
    "lookup": {"lookup_file": "ref/universal_currency.txt"},
    "conditional_lookup": {"lookup_file": "ref/universal_currency.txt"},
    "checksum": {"checksum_algorithm": "luhn"},
    "cross_field_range": {"cross_min_field": "lo", "cross_max_field": "hi"},
    "field_sum": {"sum_fields": ["a", "b"], "sum_equals": 10},
    "conditional_value": {"must_equal": "x"},
    "date_diff": {"date_diff_field": "start", "date_diff_unit": "days", "min": 0, "max": 3},
    "ratio_check": {"ratio_numerator": "a", "ratio_denominator": "b", "min": 0, "max": 1},
    "geospatial_bounds": {"geo_lon_field": "lon", "geo_min_lat": -90, "geo_max_lat": 90,
                          "geo_min_lon": -180, "geo_max_lon": 180},
    "age_match": {"dob_field": "dob"},
}


def _rule(rule_type, severity):
    kw = {"name": f"r_{rule_type}", "type": rule_type, "field": "f",
          "error_message": "THRESHOLD-42 contract text", **_PARAMS.get(rule_type, {})}
    if severity is not None:
        kw["severity"] = severity
    try:
        return Rule(**kw)
    except Exception:
        return Rule.model_construct(**kw)


def test_keep_list_is_pinned():
    assert KEEP_ADVICE_ON_WARNING == frozenset(KEEP_LIST)
    assert WARNING_FIX == SENTENCE
    assert WARNING_EXPLANATION == EXPLANATION_SENTENCE


@pytest.mark.parametrize("rule_type", ALL_TYPES)
def test_suggested_fix_by_severity(rule_type):
    error_fix = quick_fix(rule_type)
    assert quick_fix(rule_type, severity="error") == error_fix
    assert error_fix != SENTENCE
    warning_fix = quick_fix(rule_type, severity="warning")
    if rule_type in KEEP_LIST:
        assert warning_fix == error_fix
    else:
        assert warning_fix == SENTENCE


@pytest.mark.parametrize("rule_type", sorted(ERROR_ADVICE))
def test_error_advice_reworded(rule_type):
    assert quick_fix(rule_type) == ERROR_ADVICE[rule_type]


@pytest.mark.parametrize("rule_type", ALL_TYPES)
@pytest.mark.parametrize("severity", SEVERITIES)
def test_no_advice_moves_the_value_or_quotes_the_contract(rule_type, severity):
    rule = _rule(rule_type, severity)
    fix = quick_fix(rule_type, rule.error_message,
                    compare_to=getattr(rule, "compare_to", "") or "",
                    severity=severity or "error")
    for banned in BANNED:
        assert banned not in (fix or "")
    assert "THRESHOLD-42" not in (fix or "")
    assert "other" not in (fix or "").split()  # compare_to is never quoted


@pytest.mark.parametrize("rule_type", ALL_TYPES)
@pytest.mark.parametrize("severity", SEVERITIES)
def test_explanation_sentence_only_on_warnings_outside_keep_list(rule_type, severity):
    explanation = explain_rule(_rule(rule_type, severity))["explanation"]
    if severity == "warning" and rule_type not in KEEP_LIST:
        assert explanation.endswith(" " + EXPLANATION_SENTENCE)
        assert explanation.count(EXPLANATION_SENTENCE) == 1
    else:
        assert EXPLANATION_SENTENCE not in explanation


@pytest.mark.parametrize("rule_type", ALL_TYPES)
@pytest.mark.parametrize("severity", SEVERITIES)
def test_augmentation_layer_reads_severity(rule_type, severity):
    """_add_suggested_fixes (what /validate and /validate/batch return)."""
    rule = _rule(rule_type, severity)
    entry = {"field": "f", "rule": rule.name, "message": rule.error_message,
             "severity": severity or "error", "error_code": "X"}
    fix = _add_suggested_fixes([entry], [rule])[0]["suggested_fix"]
    if severity == "warning" and rule_type not in KEEP_LIST:
        assert fix == SENTENCE
    else:
        assert fix != SENTENCE


@pytest.mark.parametrize("severity", SEVERITIES)
def test_type_mismatch_keeps_send_a_number_at_every_severity(severity):
    """Not a number is a format problem, not a nudge: the managed engine keeps
    this advice on warnings too (Mac BT, 2026-12-04)."""
    rule = _rule("max", severity)
    entry = {"field": "f", "rule": rule.name,
             "message": "max rule on field 'f' expected numeric value, got string",
             "severity": severity or "error", "error_code": "OPENDQV_TYPE_MISMATCH"}
    assert _add_suggested_fixes([entry], [rule])[0]["suggested_fix"] == (
        "Send a number: a JSON number, or text holding a plain decimal such as "
        "42, -1.50 or 2.5e3 (spaces around it are ignored). Received string."
    )


# The managed engine's advice at error severity, word for word (Mac BT,
# 2026-12-04). Every rule type has advice; only an unknown type gets None.
CLOUD_TABLE = {
    "not_empty": "Provide a non-empty value.",
    "not_empty_string": "Provide a non-empty JSON string (quoted). Send identifiers as strings to preserve canonical form such as leading zeros.",
    "regex": "Check the expected format in the error message and match it exactly.",
    "min_length": "Provide a longer string value.",
    "max_length": "Shorten the value to fit within the allowed length.",
    "date_format": "Use ISO 8601 format: YYYY-MM-DD (e.g. 2026-03-24).",
    "lookup": "Value must exactly match an entry in the reference list (case-sensitive).",
    "conditional_lookup": "Value must exactly match an entry in the reference list (case-sensitive).",
    "allowed_values": "Value must be one of the allowed values listed in the error message.",
    "forbidden_values": "Replace the placeholder with the real value — this field must not be any of the forbidden values listed in the error message.",
    "unique": "Remove duplicate values — this field must be unique across all records in the batch.",
    "required_if": "Provide a value when the condition described in the error message is met.",
    "forbidden_if": "Remove or clear the value when the condition described in the error message is met.",
    "conditional_value": "Set a value matching the condition described in the error message.",
    "age_match": "Verify the date matches the corresponding age field.",
    "geospatial_bounds": "Provide coordinates within the allowed geographic bounds.",
    "checksum": "Recompute the checksum using the documented algorithm.",
    **ERROR_ADVICE,
}


def test_cloud_table_covers_every_rule_type():
    assert set(CLOUD_TABLE) == set(RULE_TYPES)


@pytest.mark.parametrize("rule_type", sorted(CLOUD_TABLE))
def test_error_advice_matches_the_managed_engine(rule_type):
    assert quick_fix(rule_type) == CLOUD_TABLE[rule_type]


@pytest.mark.parametrize("severity", SEVERITIES)
def test_date_format_with_its_own_layout(severity):
    layout_fix = "Use the date layout this contract declares for the field (the error message names it)."
    rule = _rule("date_format", severity)  # _PARAMS declares format %Y-%m-%d
    entry = {"field": "f", "rule": rule.name, "message": "bad date",
             "severity": severity or "error", "error_code": "X"}
    assert _add_suggested_fixes([entry], [rule])[0]["suggested_fix"] == layout_fix
    plain = _rule("date_format", severity)
    plain.format = None
    assert _add_suggested_fixes([entry], [plain])[0]["suggested_fix"] == CLOUD_TABLE["date_format"]


@pytest.mark.parametrize("severity", SEVERITIES)
def test_unique_post_pass_in_a_batch(severity):
    rule = _rule("unique", severity)
    rule.field = "ref"
    result = validate_batch([{"ref": "A"}, {"ref": "A"}], [rule])
    entries = [e for r in result["results"] for e in r["errors"] + r["warnings"]]
    assert entries, result
    fixes = {e["suggested_fix"] for e in _add_suggested_fixes(entries, [rule])}
    if severity == "warning":
        assert fixes == {SENTENCE}
    else:
        assert fixes == {quick_fix("unique")}


def test_large_payment_review_flag_end_to_end(client, auth_headers):
    """The case that started it: banking's warning-severity max rule."""
    body ={"contract": "banking_transaction", "record": _banking_record()}
    r = client.post("/api/v1/validate", json=body, headers=auth_headers)
    assert r.status_code == 200, r.text
    flagged = [w for w in r.json()["warnings"] if w["rule"] == "amount_large_transaction_warning"]
    assert flagged and flagged[0]["suggested_fix"] == SENTENCE
    batch = client.post("/api/v1/validate/batch",
                        json={"contract": "banking_transaction", "records": [_banking_record()]},
                        headers=auth_headers)
    assert batch.status_code == 200, batch.text
    flagged = [w for w in batch.json()["results"][0]["warnings"]
               if w["rule"] == "amount_large_transaction_warning"]
    assert flagged and flagged[0]["suggested_fix"] == SENTENCE
    explain = client.get(
        "/api/v1/contracts/banking_transaction/explain/amount/amount_large_transaction_warning",
        headers=auth_headers)
    assert explain.status_code == 200, explain.text
    assert explain.json()["explanation"].endswith(EXPLANATION_SENTENCE)


def _banking_record():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from conformance_clean_rows import CLEAN_ROWS
    return {**CLEAN_ROWS["banking_transaction"][0], "amount": 90000}


def test_single_path_warning_entry_carries_severity():
    """The augmentation layer keys off the entry's severity; pin that the
    engine reports it on a warning."""
    rule = _rule("max", "warning")
    rule.field = "amount"
    out = validate_record({"amount": 11}, [rule])
    assert out["warnings"] and out["warnings"][0]["severity"] == "warning"


# Regex variants (Mac BT, 2026-12-04): applied before the table, at every
# severity (regex is on the keep-list). Never quotes a custom pattern.
@pytest.mark.parametrize("severity", SEVERITIES)
@pytest.mark.parametrize("pattern,negate,expected", [
    ("builtin:semver", False, "Provide a value in the semver format."),
    ("builtin:cve_id", False, "Provide a value in the cve id format."),
    ("builtin:iso-date", True, "The value must not be in the iso date format."),
    ("^SECRET-[0-9]+$", True,
     "The value matches a pattern this rule forbids — change it so it no longer "
     "matches (the error message describes the pattern)."),
    ("^SECRET-[0-9]+$", False,
     "Check the expected format in the error message and match it exactly."),
])
def test_regex_variants(severity, pattern, negate, expected):
    rule = Rule.model_construct(name="r_regex", type="regex", field="f",
                                pattern=pattern, negate=negate,
                                severity=severity or "error", error_message="m")
    entry = {"field": "f", "rule": "r_regex", "message": "m",
             "severity": severity or "error", "error_code": "X"}
    fix = _add_suggested_fixes([entry], [rule])[0]["suggested_fix"]
    assert fix == expected
    assert "SECRET" not in fix
