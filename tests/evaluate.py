"""Scores the decision component. Run from the repository root:

    python tests/evaluate.py              all numbers in the write-up
    python tests/evaluate.py --verbose    also print every wrong case

A case is correct when the action equals one of the accepted answers in kit_expected.json or scenarios.json
(direction, target and the report's "found" are compared; the wording of the reason is not).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACK = ROOT / "round1" / "track2_decision"
sys.path.insert(0, str(TRACK / "starter"))
import decision  # noqa: E402

PRIORS = {e["id"]: e for e in json.loads((TRACK / "prior_experiences.json").read_text())}


def load_cases():
    expected = json.loads((ROOT / "tests" / "kit_expected.json").read_text())
    kit = [{**sc, "accept": expected[sc["id"]]} for sc in json.loads((TRACK / "scenarios.json").read_text())]
    return {"kit, 7 required": [c for c in kit if c["id"].startswith("s")],
            "kit, 4 optional": [c for c in kit if c["id"].startswith("x")],
            "own scenarios": json.loads((ROOT / "tests" / "scenarios.json").read_text()),
            "own, fresh batch": json.loads((ROOT / "tests" / "fresh_scenarios.json").read_text())}


def run_case(case):
    """-> (correct, allowed, output). `allowed` = passes check_format and check_rules."""
    args = (case["instruction"], case["current_observation"], [PRIORS[i] for i in case["prior_experience_ids"]],
            case["current_run_memory"])
    out = decision.decide(*args)
    mission, action = decision.parse_mission(case["instruction"]), out["action"]
    flat = {**{k: v for k, v in action.items() if k != "report"}, **({"found": action["report"]["found"]} if "report" in action else {})}
    correct = flat in case["accept"] and all(mission[k] == v for k, v in case.get("expect_mission", {}).items())
    allowed = not decision.check_format(action, case["current_observation"]) and \
        not decision.check_rules(action, case["current_observation"], mission, case["current_run_memory"])
    return correct, allowed, out


def score(cases):
    results = [(c, *run_case(c)) for c in cases]
    return sum(r[1] for r in results), sum(r[2] for r in results), [r for r in results if not r[1]]


if __name__ == "__main__":
    print(f"{'set':<18}{'correct':>10}{'allowed':>10}")
    for name, cases in load_cases().items():
        right, allowed, wrong = score(cases)
        print(f"{name:<18}{right:>7}/{len(cases):<3}{allowed:>6}/{len(cases)}")
        for case, _, _, out in wrong:
            print("   wrong:", case["id"], "->", json.dumps(out["action"]) if "--verbose" in sys.argv else "")
