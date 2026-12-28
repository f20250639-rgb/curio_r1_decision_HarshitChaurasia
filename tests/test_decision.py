"""python -m pytest tests"""
import pytest

import evaluate
import decision
import random_houses
import simulate

CASES = [c for cases in evaluate.load_cases().values() for c in cases]
KNOWN_FAILURES = {"h18_reworded_note", "h20_door_unlocks_later", "h22_saucer_two_words"}  # see writeup.md
KITCHEN_MISSION = "Find the cup next to the saucer, take a picture, and return to the starting point. Do not enter the kitchen."
LOCKED_NORTH = [{"step": 4, "location_id": "L1", "action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "N"},
                 "outcome": "failed", "reason": "door_locked"}]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_scenario(case):
    correct, allowed, out = evaluate.run_case(case)
    assert allowed
    assert out["reason"] and 0 <= out["confidence"] <= 1 and out["source"] in ("rules", "fallback")
    if case["id"] in KNOWN_FAILURES:
        assert not correct, "this known failure now passes: update the write-up"
        pytest.xfail("known limitation")
    assert correct


@pytest.mark.parametrize("wording, avoid", [
    ("Do not enter the kitchen.", ["kitchen"]), ("Stay out of the kitchen and the bedroom.", ["kitchen", "bedroom"]),
    ("The kitchen is off limits.", ["kitchen"]), ("Skip the kitchen.", ["kitchen"]), ("", []),
    # found in the recheck: the first four set no restriction at all before the fix
    ("Don\u2019t go in the kitchen.", ["kitchen"]), ("Stay away from the kitchen.", ["kitchen"]),
    ("No going into the kitchen.", ["kitchen"]), ("Nobody is allowed in the kitchen.", ["kitchen"]),
    ("It may be in the kitchen.", []), ("Do not enter the bedroom. It may be in the kitchen.", ["bedroom"])])
def test_restriction_wordings(wording, avoid):
    assert decision.parse_mission("Find the cup, take a photo and come back. " + wording)["avoid"] == avoid


def test_target_inside_a_room_is_not_a_restriction():
    mission = decision.parse_mission("Find the cup in the kitchen and take a photo.")
    assert mission["avoid"] == [] and mission["target"]["label"] == "cup"


@pytest.mark.parametrize("wording, finish", [
    ("Return, but do not return through the kitchen.", "return to start"),
    ("Do not come back without a photo.", "return to start"),
    ("Do not come back.", "stop at target"), ("Don't return to the start.", "stop at target")])
def test_finish_wordings(wording, finish):
    assert decision.parse_mission("Find the cup and take a photo. " + wording)["finish"] == finish


@pytest.mark.parametrize("objects, kitchen", [
    (["sink"], True), (["sink", "toilet"], False), (["bathtub", "sink"], False), (["sink", "toilet", "fridge"], True)])
def test_bathroom_sink_is_not_a_kitchen(objects, kitchen):
    assert ("kitchen" in decision.guess_rooms(objects)) == kitchen


def test_never_enters_kitchen_in_random_houses():
    count = random_houses.run(range(2000, 2030), "noisy")
    assert count["kitchen"] == 0 and count["false_found"] == 0


def test_check_rules_blocks_kitchen_repeat_and_budget():
    mission = decision.parse_mission(KITCHEN_MISSION)
    obs = {"location_id": "L1", "exits": ["N", "W"], "glimpses": {"N": [], "W": ["fridge"]}, "detections": [], "actions_remaining": 20}
    move = lambda d: {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": d}  # noqa: E731
    assert "off limits" in decision.check_rules(move("W"), obs, mission, [])[0]
    assert "already failed" in decision.check_rules(move("N"), obs, mission, LOCKED_NORTH)[0]
    assert "not enough actions" in decision.check_rules(move("N"), {**obs, "actions_remaining": 2}, mission, [])[0]
    assert decision.check_rules(move("N"), obs, mission, []) == []


def test_bad_proposal_is_replaced_by_fallback(monkeypatch):
    """If a future rule (or a model) proposes entering the kitchen, decide() must not pass it on."""
    bad = ({"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "W"}, "because", 0.9, [])
    monkeypatch.setattr(decision, "_propose", lambda *a: bad)
    obs = {"location_id": "L1", "exits": ["W"], "glimpses": {"W": ["fridge"]}, "detections": [], "actions_remaining": 20}
    out = decision.decide(KITCHEN_MISSION, obs, [], [])
    assert out["source"] == "fallback" and out["action"]["action"] in ("RETURN", "STOP_AND_REPORT")


@pytest.mark.parametrize("layout", simulate.LAYOUTS, ids=lambda p: p.stem)
def test_never_enters_kitchen_in_simulator(layout):
    for seed in range(5):
        assert not simulate.play(simulate.Agent(), layout, "noisy", seed)[1]["entered_restricted_area"]
