"""llms.txt is what AI assistants read about OpenDQV Core; its facts must match the engine.

Before this guard, llms.txt said "The 24 types" after forbidden_values made 25,
and said an error-severity failure "returns 422" when /validate answers 200.
"""

import re
from pathlib import Path

from opendqv.core.rule_parser import RULE_TYPES

ROOT = Path(__file__).resolve().parent.parent
LLMS = (ROOT / "llms.txt").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_rule_type_list_matches_engine():
    m = re.search(r"The (\d+) types in the engine's dispatch table: (.+?)\. `min_age`", LLMS)
    assert m, "rule-type sentence not found in llms.txt"
    listed = set(re.findall(r"`([a-z_]+)`", m.group(2)))
    assert listed == set(RULE_TYPES)
    assert int(m.group(1)) == len(RULE_TYPES)


def test_failing_record_is_not_described_as_422():
    assert "returns 422" not in LLMS


def test_observation_mode_and_pipelines_are_described():
    for text in (LLMS, README):
        assert '"observe_only": true' in text
        assert "would_have_failed" in text
        assert "/validate/batch" in text
        assert "docs/observation_mode.md" in text


def test_cloud_lines_are_identical_in_readme_and_llms():
    # Checked word for word against opendqv.com; README and llms.txt must not drift apart.
    lines = [
        "OpenDQV Cloud runs the same contracts on a managed engine: the engine answers in under a millisecond; your network round-trip adds to that.",
        "The first request after an idle period typically takes under 30 seconds while the engine starts; subsequent requests are answered immediately.",
        "OpenDQV Cloud always requires authentication.",
        "A tamper-evident audit trail run for you, in the region you choose.",
    ]
    for line in lines:
        assert line in README, line
        assert line in LLMS, line
