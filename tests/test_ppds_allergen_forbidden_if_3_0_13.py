"""ppds_menu_item: a cereal or tree-nut list on an item declared free of that allergen is refused.

Mirrors the OpenDQV Cloud golden library (cloud-leads-2026-12-08). Before this,
"contains_gluten: false" with "gluten_cereal_types: wheat" passed the starter.
Sulphites deliberately get no such rule: declaration applies only above
10 mg/kg total SO2 (Reg. 1169/2011 Annex II point 12), so a sub-threshold
sulphites_ppm on a "no sulphites" item is lawful.
"""
import copy
import json
from pathlib import Path

import pytest

from opendqv.core.contracts import ContractRegistry
from opendqv.core.validator import validate_batch, validate_record

ROOT = Path(__file__).resolve().parent.parent
GLUTEN = "gluten_cereal_types_forbidden_if_no_gluten"
NUTS = "tree_nut_types_forbidden_if_no_tree_nuts"

CASES = [
    ("no gluten, no list", {}, True, set()),
    ("no gluten, wheat", {"gluten_cereal_types": "wheat"}, False, {GLUTEN}),
    ("no gluten, [wheat]", {"gluten_cereal_types": ["wheat"]}, False, {GLUTEN}),
    ("no gluten (bool), wheat", {"contains_gluten": False, "gluten_cereal_types": "wheat"}, False, {GLUTEN}),
    ("no gluten, blank", {"gluten_cereal_types": ""}, True, set()),
    ("no gluten, whitespace", {"gluten_cereal_types": "  "}, True, set()),
    ("no gluten, []", {"gluten_cereal_types": []}, True, set()),
    ("no gluten, null", {"gluten_cereal_types": None}, True, set()),
    ("gluten, wheat", {"contains_gluten": "true", "gluten_cereal_types": "wheat"}, True, set()),
    ("gluten (bool), [wheat, oats]", {"contains_gluten": True, "gluten_cereal_types": ["wheat", "oats"]}, True, set()),
    ("no tree nuts, almonds", {"tree_nut_types": "almonds"}, False, {NUTS}),
    ("tree nuts, almonds", {"contains_tree_nuts": "true", "tree_nut_types": "almonds"}, True, set()),
    ("no tree nuts, blank", {"tree_nut_types": ""}, True, set()),
    ("no sulphites, 5 ppm (lawful)", {"sulphites_ppm": 5}, True, set()),
]


@pytest.fixture(scope="module")
def contract(tmp_path_factory):
    import shutil
    d = tmp_path_factory.mktemp("contracts")
    shutil.copytree(ROOT / "opendqv" / "contracts", d, dirs_exist_ok=True)
    return ContractRegistry(d).get("ppds_menu_item")


@pytest.fixture(scope="module")
def base():
    lines = (ROOT / "tests/fixtures/conformance/frozen/minimal_clean.jsonl").read_text(encoding="utf-8").splitlines()
    rec = next(json.loads(line)["record"] for line in lines if '"ppds_menu_item"' in line)
    assert rec["contains_gluten"] == "false" and rec["contains_tree_nuts"] == "false"
    return rec


def _records(base):
    out = []
    for _, change, _, _ in CASES:
        r = copy.deepcopy(base)
        r.update(change)
        out.append(r)
    return out


def test_rule_count_matches_cloud(contract):
    assert len(contract.rules) == 47
    by_name = {r.name: r for r in contract.rules}
    assert by_name[GLUTEN].type == by_name[NUTS].type == "forbidden_if"
    assert not any(r.type == "forbidden_if" and r.field == "sulphites_ppm" for r in contract.rules)
    # Cloud's wording, byte for byte: the remedy is to clear the list or declare the allergen.
    assert by_name[GLUTEN].error_message == (
        "gluten_cereal_types must be blank when contains_gluten is false — "
        "clear it, or set contains_gluten to true if the item contains gluten")
    assert by_name[NUTS].error_message == (
        "tree_nut_types must be blank when contains_tree_nuts is false — "
        "clear it, or set contains_tree_nuts to true if the item contains a tree nut")


@pytest.mark.parametrize("i", range(len(CASES)), ids=[c[0] for c in CASES])
def test_decision_table_single_path(contract, base, i):
    _, _, valid, errors = CASES[i]
    res = validate_record(_records(base)[i], contract.rules, "ppds_menu_item")
    assert res["valid"] is valid
    assert {e["rule"] for e in res["errors"]} == errors


def test_decision_table_batch_path_agrees(contract, base):
    recs = _records(base)
    batch = validate_batch(recs, contract.rules, "ppds_menu_item")["results"]
    for (name, _, valid, errors), b in zip(CASES, batch):
        assert b["valid"] is valid, name
        assert {e["rule"] for e in b["errors"]} == errors, name
