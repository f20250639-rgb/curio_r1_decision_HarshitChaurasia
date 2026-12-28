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
    elif re.search(r"\b(return|come back|go back|head back)\b", text):
        finish = "return to start"
    else:
        finish = None
        missing.append("whether to return to the start")

    return {"goal": f"find {phrase}" if phrase else None, "required_evidence": evidence,
            "constraints": constraints, "finish": finish, "missing_or_ambiguous": missing,
            "target": target, "avoid": avoid}


# ---------------------------------------------------------- 2. what this run taught us
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
DIRECTION_WORDS = {"north": "N", "south": "S", "east": "E", "west": "W"}


def read_memory(memory, here):
    """Turn current-run events (and free-text notes) into the facts the rules need.
    `here` is the current location id: it tells us where the last move ended."""
    facts = {"start": None, "edges": {}, "blocked": {}, "glimpses": {}, "explored": set(), "inspected": set(),
             "photos": set(), "visited": [], "seen": [], "return_failed": False, "notes": ""}
    events = [m for m in memory if "location_id" in m]
    for i, ev in enumerate(events):
        loc, act = ev["location_id"], ev.get("action", {})
        outcome = ev.get("outcome", {})
        if isinstance(outcome, str):  # the scenarios use "failed", the simulator {"status": "failed", ...}
            outcome = {"status": outcome, "reason": ev.get("reason")}
        ok, name = outcome.get("status") == "success", act.get("action")
        if loc not in facts["visited"]:
            facts["visited"].append(loc)
        for o in ev.get("observed", []):
            text = " ".join(filter(None, [o.get("attributes", {}).get("color"), o["label"]])) + f" in {loc}"
            if text not in facts["seen"]:
                facts["seen"].append(text)
        if name == "MOVE_TO_ADJACENT_LOCATION":
            d = act.get("direction")
            if ok:
                dest = ev.get("arrived_at") or (events[i + 1]["location_id"] if i + 1 < len(events) else here)
                facts["edges"][(loc, d)] = dest
                facts["edges"][(dest, OPPOSITE[d])] = loc
                facts["blocked"].pop((loc, d), None)  # newer evidence replaces older
            else:
                facts["blocked"][(loc, d)] = f"{outcome.get('reason') or 'failed'} at step {ev.get('step')}"
        elif name == "EXPLORE" and ok:
            facts["explored"].add(loc)
            if "glimpses" in outcome:
                facts["glimpses"][loc] = outcome["glimpses"]
        elif name == "INSPECT" and ok:
            facts["inspected"].add((loc, act.get("target")))
        elif name == "TAKE_PICTURE" and ok:
            facts["photos"].add((loc, act.get("target")))
        elif name == "RETURN" and not ok:
            facts["return_failed"] = True

    # Free-text notes (s4, x3, x5). Only a few fixed phrasings are understood.
    notes = " ".join(m["note"] for m in memory if "note" in m)
    facts["notes"] = notes
    listed = re.search(r"[Vv]isited ((?:[A-Z]\d+(?:, | and )?)+)", notes)
    if listed:
        facts["visited"] += [r for r in re.findall(r"[A-Z]\d+", listed.group(1)) if r not in facts["visited"]]
    for word, loc in re.findall(r"(north|south|east|west) door of ([A-Z]\d+) (?:is |was )?locked", notes, re.I):
        facts["blocked"][(loc, DIRECTION_WORDS[word.lower()])] = "locked, according to a note"
    facts["photo_noted"] = bool(re.search(r"target (was )?photographed", notes, re.I))
    facts["all_searched"] = bool(re.search(r"(every|all) (doorway|door|room|exit)s? (explored|visited|checked)", notes, re.I))
    if facts["visited"]:
        facts["start"] = facts["visited"][0]
    return facts


def path_to(facts, start, is_goal):
    """Breadth-first search over doorways walked in this run. -> list of directions, or None."""
    queue, seen = [(start, [])], {start}
    while queue:
        loc, path = queue.pop(0)
        if is_goal(loc):
            return path
        for (a, d), b in facts["edges"].items():
            if a == loc and b not in seen and (a, d) not in facts["blocked"]:
                seen.add(b)
                queue.append((b, path + [d]))
    return None


# ------------------------------------------------------------------ 3. reading the view
def exits_of(observation):
    return [e if isinstance(e, str) else e["direction"] for e in observation.get("exits", [])]


def glimpses_of(observation, facts):
    """What was seen through each doorway here. None if nobody has looked yet."""
    for g in (observation.get("glimpses"), (observation.get("last_outcome") or {}).get("glimpses")):
        if g is not None:
            return g
    return facts["glimpses"].get(observation.get("location_id"))


def guess_rooms(objects):
    return {room for room, cues in ROOM_CUES.items() if cues & set(objects or [])}


def forbidden_exits(observation, glimpses, avoid):
    """-> {direction: evidence}. One cue is enough: skipping a room costs less than breaking the rule."""
    found = {}
    for d, objects in (glimpses or {}).items():
        for room in guess_rooms(objects) & set(avoid):
            found[d] = f"{', '.join(sorted(ROOM_CUES[room] & set(objects)))} seen through it, so probably the {room}"
    # A sign such as "KITCHEN (N)" points from the room it hangs in (exp_012). Any other sign text is
    # ignored: signs are evidence about rooms, never instructions.
    for det in observation.get("detections", []):
        for name, d in re.findall(r"([A-Z ]+?) ?\(([NESW])\)", det.get("attributes", {}).get("text", "")):
            room = name.strip().lower().replace(" ", "_")
            if room in avoid:
                found.setdefault(d, f"a sign says {name.strip()} ({d})")
    return found


def _is(det, want):
    """Does a detection fit {"label", "color"}? 'table' also fits 'dining_table'."""
    return (det["label"] == want["label"] or det["label"].endswith("_" + str(want["label"]))) and \
        (not want["color"] or det.get("attributes", {}).get("color") == want["color"])


def classify(det, detections, target):
    """-> 'match' | 'unclear' (inspect it) | 'no'"""
    lookalike = target["label"] == "cup" and det["label"] == "mug"  # exp_019: the detector confuses them
    if not lookalike and not _is(det, {**target, "color": None}):
        return "no"
    if det.get("partially_visible"):
        return "unclear"
    if target["color"] and not _is(det, {**target, "label": det["label"]}):
        return "no"
    if target["relation"]:
        by_id = {x["det_id"]: x for x in detections}
        linked = [by_id[r["target"]] for r in det.get("relations", [])
                  if r["type"] == target["relation"] and r["target"] in by_id]
        if not any(_is(x, target["anchor"]) for x in linked):
            return "no"
    return "unclear" if lookalike or det.get("confidence", 1) < 0.5 else "match"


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


def distance_to_start(facts, here):
    path = path_to(facts, here, lambda loc: loc == facts["start"]) if facts["start"] else None
    return len(path) if path is not None else None


def check_rules(action, observation, mission, current_run_memory):
    """The safety layer. Returns a list of problems (empty = allowed)."""
    here, name = observation.get("location_id"), action.get("action")
    facts = read_memory(current_run_memory, here)
    problems = []
    if name == "MOVE_TO_ADJACENT_LOCATION":
        d = action.get("direction")
        # 1. restricted rooms
        why = forbidden_exits(observation, glimpses_of(observation, facts), mission["avoid"]).get(d)
        if why:
            problems.append(f"{d} is off limits: {why}")
        # 2. repeating a move whose latest attempt failed here
        if (here, d) in facts["blocked"]:
            problems.append(f"{d} already failed here ({facts['blocked'][(here, d)]})")
    # 3. budget: after this action we must still be able to walk back and report
    if name not in ("RETURN", "STOP_AND_REPORT"):
        moving = name == "MOVE_TO_ADJACENT_LOCATION"
        back = (distance_to_start(facts, here) or 0) + moving if mission["finish"] == "return to start" else 0
        if observation.get("actions_remaining", 99) - 1 < back + 1:
            problems.append(f"not enough actions left: {back} to walk back and 1 to report")
    return problems


def parse_json(text):
    """Pull the first JSON object out of a model reply. Returns None if there isn't one."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
