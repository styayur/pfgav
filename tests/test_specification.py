# SPDX-License-Identifier: AGPL-3.0-only
"""Cross-check the normative registry, example contract and public experience boundary."""

import json
from pathlib import Path
import re

import jsonschema
import pytest

from pfgav import __version__, cli, core, measurement

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/foundation"
LIBRARY = DOCS / "experience"
SPEC = core.read_json(ROOT / "pfgav/specification.json")
LICENSE = "CC-BY-SA-4.0"


def bilingual(strings):
    assert set(strings) == {"en", "zh"}
    assert all(isinstance(value, str) and value.strip() for value in strings.values())
    assert re.search(r"[\u4e00-\u9fff]", strings["zh"])


def test_bilingual_rules_and_executable_metrics():
    assert SPEC["license"] == LICENSE and SPEC["version"] == "1.0"
    assert [s["id"] for s in SPEC["sections"]] == [
        "principles", "specification", "architecture", "quickstart", "measurement", "experience"
    ]
    rules = {}
    for section in SPEC["sections"]:
        bilingual(section["title"])
        assert section["rules"]
        for rule in section["rules"]:
            assert rule["id"] not in rules
            rules[rule["id"]] = rule
            for field in ("title", "text", "scope", "verify", "exception"):
                bilingual(rule[field])
    assert tuple(k for k in rules if k.startswith("P")) == measurement.PRINCIPLES
    assert tuple(rules["S03"]["gates"]) == core.GATES
    pgi = measurement.measure([], False, [])
    assert rules["M00"]["algorithm"] == pgi["version"]
    for i, metric in enumerate(pgi["metrics"], 1):
        rule = rules[f"M{i:02}"]
        assert rule["principle"] == metric["id"]
        assert rule["id"] == metric["indicator"]
        assert rule["implemented"] is metric["implemented"] is True
        assert "weight" not in rule
        assert all("UNKNOWN" in value for value in rule["exception"].values())
        assert metric["state"] == "UNKNOWN" and metric["percent"] is None


def test_contract_schema_matches_the_cli(tmp_path):
    schema = core.read_json(DOCS / "contract.schema.json")
    validator = jsonschema.Draft202012Validator(schema)
    validator.check_schema(schema)
    contract = cli._contract(DOCS / "pfgav.json")
    assert contract["versioning"]["scheme"] == "zerover" and __version__.startswith("0.")
    validator.validate(contract)
    for scheme in ("semver", "zerover", "calver", "rolling", "revision", "unversioned", "custom"):
        record = dict(contract, versioning=dict(contract["versioning"], scheme=scheme))
        validator.validate(record)
        path = tmp_path / "contract.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        assert cli._contract(path) == record
    for bad in ({"versioning": {}}, {"profile": "unknown"}, {"lifecycle": " "},
                {"verification": [None]}, {"cost": {"max_gets": 0}}, {"extra": "write"}):
        record = dict(contract, **bad)
        assert not validator.is_valid(record)
        path.write_text(json.dumps(record), encoding="utf-8")
        with pytest.raises((ValueError, KeyError)):
            cli._contract(path)


def test_portfolio_history_and_release_criteria_are_independent():
    historical = core.read_json(LIBRARY / "observations.json")["assurance_vi"]
    assert historical == {
        "G1": "PASS", "G2": "WARN", "G3": "WARN", "G4": "PASS", "G5": "PASS",
        "G6": "PASS", "G7": "BLOCKED", "G8": "WARN", "G9": "PASS", "overall": "BLOCKED",
    }
    criteria = (DOCS / "acceptance.md").read_text(encoding="utf-8")
    assert tuple(re.findall(r"^\| (F\d+) \|", criteria, re.M)) == core.FOUNDATION
    gates = {gate: historical[gate] for gate in core.GATES}
    result = core.verdicts(gates, dict.fromkeys(core.FOUNDATION, "UNKNOWN"))
    assert result == {"assurance": "BLOCKED", "release_eligibility": "UNKNOWN"}


def test_candidate_traceability():
    observed = core.read_json(LIBRARY / "observations.json")
    proposed = core.read_json(LIBRARY / "candidates.json")
    assert observed["license"] == proposed["license"] == LICENSE
    assert set(proposed) == {"license", "candidates"}
    observations = observed["observations"]
    candidates = proposed["candidates"]
    assert len({o["id"] for o in observations}) == len(observations) >= 9
    assert len({c["id"] for c in candidates}) == len(candidates) >= 9
    for item in observations:
        assert set(item) == {"id", "source", "reference", "fact"}
        assert item["source"] and item["reference"].startswith("https://github.com/")
        bilingual(item["fact"])
    for item in candidates:
        assert set(item) == {"id", "observation", "title", "suggestion", "condition", "limit"}
        assert item["observation"] in {o["id"] for o in observations}
        for key in ("title", "suggestion", "condition", "limit"):
            bilingual(item[key])


def test_official_knowledge_stays_empty_without_owner_decision():
    # A field claiming approval inside a proposal cannot admit it. No owner decisions
    # were supplied for Foundation. A future admission must be reviewed explicitly.
    assert core.read_json(LIBRARY / "approved.json") == {"license": LICENSE, "approved": []}
    assert {p.name for p in LIBRARY.iterdir()} == {"approved.json", "observations.json", "candidates.json"}


def test_entry_points_match_and_link_existing_material():
    for directory in (ROOT, DOCS):
        en, zh = [(directory / file).read_text(encoding="utf-8")
                  for file in ("README.md", "README.zh-CN.md")]
        assert re.findall(r"```sh\n(.*?)```", en, re.S) == re.findall(r"```sh\n(.*?)```", zh, re.S)
        for doc in (en, zh):
            assert ("SPDX-License-" + f"Identifier: {LICENSE}") in doc
            assert "LICENSE_POLICY.md" in doc
            for target in re.findall(r"\]\(([^)]+)\)", doc):
                if "://" not in target:
                    assert (directory / target.split("#")[0]).exists(), target
