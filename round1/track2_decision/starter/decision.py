"""Track 2: a rules-only decision component. No model is used.

Reading order:
    parse_mission()  instruction text -> structured mission
    read_memory()    this run's events -> facts (blocked doors, walked route, photos, ...)
    check_rules()    may this action be taken? (kitchen, repeated failure, budget)
    decide()         picks one action and says why
"""
import json
import re

ACTIONS = {
    "EXPLORE": [],
    "MOVE_TO_ADJACENT_LOCATION": ["direction"],
    "INSPECT": ["target"],
    "TAKE_PICTURE": ["target"],
    "RETURN": [],
    "STOP_AND_REPORT": ["report"],
}


# Large objects that hint at a room type. Based on exp_022 (fridge/stove/sink = kitchen) and the kit's rooms.
ROOM_CUES = {
    "kitchen": {"fridge", "stove", "sink", "counter", "oven", "kettle"},
    "dining_room": {"dining_table"},
    "living_room": {"sofa", "tv", "coffee_table"},
    "study": {"desk", "bookshelf"},
    "bedroom": {"bed", "wardrobe"},
    "bathroom": {"toilet", "bathtub"},
    "storage": {"box"},
    "closet": {"vacuum"},
    "entrance": {"shoe_rack", "mat"},
}
COLORS = {"red", "green", "blue", "white", "black", "yellow", "brown", "grey", "orange", "pink"}


# ---------------------------------------------------------------- 1. the mission
def _split_noun(text):
    """'the white saucer' -> {"label": "saucer", "color": "white"}"""
    words = [w for w in re.findall(r"[a-z]+", text) if w not in {"the", "a", "an", "my"}]
    color = next((w for w in words if w in COLORS), None)
    label = "_".join(w for w in words if w not in COLORS)
    return {"label": label or None, "color": color}


def parse_mission(instruction):
    """-> {"goal", "required_evidence", "constraints": [...], "finish", "missing_or_ambiguous": [...]}

    Two extra fields are for decide(): "target" (label, color, relation, anchor) and "avoid" (room types)."""
    text = " ".join(instruction.lower().split())
    missing = []

    # What to find: the words after "find" / "picture of", up to the next clause.
    m = re.search(r"\b(?:find|locate|look for|photograph|(?:picture|photo|image) of)\s+(.+?)"
                  r"(?=[,.;!?]|\s+(?:and|then|without|but)\s|$)", text)
    phrase = re.sub(r"\b(the|a|an|my)\s+", "", m.group(1)) if m else ""
    parts = re.split(r"\s+(next to|beside|near|on top of|on|under)\s+", phrase, maxsplit=1)
    target = {**_split_noun(parts[0]), "relation": None, "anchor": None}
    if len(parts) == 3:
        relation = {"beside": "next_to", "near": "next_to", "on top of": "on"}.get(parts[1], parts[1].replace(" ", "_"))
        target.update(relation=relation, anchor=_split_noun(parts[2]))
    if not target["label"]:
        missing.append("what to find")
    elif not target["color"] and not target["relation"]:
        missing.append(f"which {target['label']}, if there is more than one")

    # Proof wanted.
    evidence = "photo" if re.search(r"\b(picture|photo|photograph|image)\b", text) else None
    if not evidence:
        missing.append("whether a photo is wanted")

    # Rooms to stay out of: room names inside a "do not enter / avoid / stay out of" clause.
    avoid = []
    for clause in re.findall(r"(?:do not|don't|never|without|avoid|stay out of|keep out of)\s+([^.;,]+)", text):
        avoid += [r for r in ROOM_CUES if r.replace("_", " ") in clause and r not in avoid]
    constraints = [f"do not enter {r.replace('_', ' ')}" for r in avoid]

    # Where to end up.
    if re.search(r"(do not|don't|no need to) (return|come back|go back)|\bstay (there|with)", text):
        finish = "stop at target"
    elif re.search(r"\b(return|come back|go back|head back|bring it back)\b", text):
        finish = "return to start"
    else:
        finish = None
        missing.append("whether to return to the start")

    return {"goal": f"find {phrase}" if phrase else None, "required_evidence": evidence,
            "constraints": constraints, "finish": finish, "missing_or_ambiguous": missing,
            "target": target, "avoid": avoid}


def decide(instruction, current_observation, prior_experiences, current_run_memory):
    """-> {"action": {...}, "reason": str, "confidence": float, "unknowns": [str, ...], "source": "llm"|"rules"|"fallback"}
    unknowns: what you still don't know that matters, e.g. "whether a saucer is next to d1"."""
    raise NotImplementedError("decide")


def check_format(action, observation):
    """Plumbing check: is this a real action with valid arguments? Returns a list of problems (empty = ok).
    Constraint and safety checks (kitchen, repeated failures, budget) are yours to add in check_rules()."""
    problems = []
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return [f"unknown action: {action!r}"]
    for arg in ACTIONS[action["action"]]:
        if arg not in action:
            problems.append(f"missing argument '{arg}'")
    if action["action"] == "MOVE_TO_ADJACENT_LOCATION":
        exits = [e if isinstance(e, str) else e["direction"] for e in observation.get("exits", [])]
        if action.get("direction") not in exits:
            problems.append(f"no doorway to the {action.get('direction')}")
    if action["action"] in ("INSPECT", "TAKE_PICTURE"):
        ids = {d["det_id"] for d in observation.get("detections", [])}
        if action.get("target") not in ids:
            problems.append(f"target {action.get('target')} is not in the current detections")
    return problems


def check_rules(action, observation, mission, current_run_memory):
    """Your safety layer. Return a list of problems. Ideas: kitchen cues, repeated failures, low budget."""
    raise NotImplementedError("check_rules")


def parse_json(text):
    """Pull the first JSON object out of a model reply. Returns None if there isn't one."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
