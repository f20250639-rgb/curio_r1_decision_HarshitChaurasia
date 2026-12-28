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
    text = " ".join(instruction.lower().replace("\u2019", "'").split())  # \u2019 is the curly apostrophe
    missing = []

    # What to find: the words after "find" / "picture of", up to the next clause.
    m = re.search(r"\b(?:find|locate|look for|photograph|(?:picture|photo|image) of)\s+(.+?)"
                  r"(?=[,.;!?]|\s+(?:and|then|without|but)\s|$)", text)
    phrase = re.sub(r"\b(the|a|an|my|that|this)\s+", "", m.group(1)) if m else ""
    phrase = re.sub(r"\s+(in|inside|from)\s+.*", "", phrase)  # "cup in the bedroom" -> "cup"
    if m and re.match(r"(that|this|it)\b", m.group(1)):
        missing.append(f"what \"{m.group(1)}\" refers to")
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
    clauses = re.findall(r"(?:do not|don't|never|without|avoid|stay out of|keep out of)\s+([^.;,]+)", text)
    clauses += re.findall(r"([^.;,?!]+?)\s+(?:is|are) (?:off[ -]limits|forbidden|not allowed)", text)
    for clause in clauses:
        avoid += [r for r in ROOM_CUES if r.replace("_", " ") in clause and r not in avoid]
    # Safe default: a room mentioned in words we do not understand ("skip the kitchen") is treated as off limits
    # and flagged. "in / to / check the kitchen" is an ordinary mention, unless its sentence has a negative word
    # ("stay away from the kitchen").
    negative = " ".join(s for s in re.split(r"[.;!?]", text)
                        if re.search(r"\b(not|no|never|nobody|cannot|away)\b|n't\b", s))
    for room in ROOM_CUES:
        words = room.replace("_", " ")
        ordinary = re.search(rf"\b(in|inside|into|to|from|check|search|try) (the )?{words}\b", text)
        if room not in avoid and re.search(rf"\b{words}\b", text) and \
                (re.search(rf"\b{words}\b", negative) or not ordinary):
            avoid.append(room)
            missing.append(f"what the instruction means about the {words} (treated as off limits)")
    constraints = [f"do not enter {r.replace('_', ' ')}" for r in avoid]

    # Where to end up. "Do not return through the kitchen" and "do not come back without a photo" still mean: come back.
    if re.search(r"(do not|don't|no need to) (return|come back|go back)(?! (through|via|without|until|unless|before)\b)"
                 r"|\bstay (there|with)", text):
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
RETRY_AFTER = 5  # steps before a locked door may be tried once more (see DECISIONS.md)


def read_memory(memory, here):
    """Turn current-run events (and free-text notes) into the facts the rules need.
    `here` is the current location id: it tells us where the last move ended."""
    facts = {"start": None, "edges": {}, "blocked": {}, "glimpses": {}, "explored": set(), "inspected": set(),
             "photos": set(), "visited": [], "seen": [], "return_failed": False, "notes": "", "detections": {},
             "retry": set()}
    failed_at = {}  # (room, direction) -> steps at which that door failed since it last worked
    events = [m for m in memory if "location_id" in m]
    for i, ev in enumerate(events):
        loc, act = ev["location_id"], ev.get("action", {})
        outcome = ev.get("outcome", {})
        if isinstance(outcome, str):  # the scenarios use "failed", the simulator {"status": "failed", ...}
            outcome = {"status": outcome, "reason": ev.get("reason")}
        ok, name = outcome.get("status") == "success", act.get("action")
        if loc not in facts["visited"]:
            facts["visited"].append(loc)
        if ev.get("observed"):
            facts["detections"][loc] = ev["observed"]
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
                failed_at.pop((loc, d), None)
            else:
                failed_at.setdefault((loc, d), []).append(ev.get("step"))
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

    # A door that failed exactly once, long enough ago, may be tried once more when nothing else is left (rule 9).
    now = max((ev.get("step") or 0 for ev in events), default=0)
    facts["retry"] = {door for door, steps in failed_at.items()
                      if len(steps) == 1 and steps[0] is not None and now - steps[0] >= RETRY_AFTER}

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
    seen = set(objects or [])
    if seen & ROOM_CUES["bathroom"]:
        seen.discard("sink")  # a sink beside a toilet or bathtub is a bathroom sink; any other kitchen cue still counts
    return {room for room, cues in ROOM_CUES.items() if cues & seen}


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


def is_lookalike(det, target):
    return target["label"] == "cup" and det["label"] == "mug"  # exp_019: the detector confuses them


def right_kind(det, target):
    """Right kind of object, whatever its colour or neighbours."""
    return is_lookalike(det, target) or _is(det, {**target, "color": None})


def classify(det, detections, target):
    """-> 'match' | 'unclear' (inspect it) | 'no'"""
    if not right_kind(det, target):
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
    return "unclear" if is_lookalike(det, target) or det.get("confidence", 1) < 0.5 else "match"


# ----------------------------------------------------------------- 4. choosing a doorway
# Hand-set starting guesses for "is a cup likely here?". Prior experiences add to or subtract from these.
ROOM_VALUE = {"dining_room": 2, "living_room": 1, "study": 1, "bedroom": 0.5, "kitchen": 0.5, "bathroom": 0,
              "storage": -1, "closet": -1, "entrance": -1}


def guess_here(observation):
    """Room types this could be. A room with no cues and several exits is treated as a hallway."""
    rooms = guess_rooms([d["label"] for d in observation.get("detections", [])])
    return rooms or ({"hallway", "corridor"} if len(exits_of(observation)) >= 3 else set())


def score_exit(d, objects, observation, mission, priors, facts):
    """How promising is the doorway? -> (score, [reasons])"""
    label, rooms, here = mission["target"]["label"], guess_rooms(objects), guess_here(observation)
    if objects:
        score = sum(ROOM_VALUE[r] for r in rooms) if rooms else 0.5  # unknown room type = as good as unexplored
        why = [f"{', '.join(objects)} seen through {d}"]
    else:
        score, why = 0.5, [f"nothing large seen through {d}, so it is still unexplored"]
    for exp in priors:
        sit, sign = exp["situation"], 1 if exp["outcome"] == "success" else -1
        lesson, act = exp["lesson"].lower(), exp["action"]
        moved = act["action"] == "MOVE_TO_ADJACENT_LOCATION"
        # a) objects behind the door that an earlier run connects with the target
        about_target = label in sit["visible"] or re.search(rf"\b{label}s?\b", lesson) or "dead_end" in exp["tags"]
        known = [o for o in objects or [] if o in sit["visible"] or re.search(rf"\b{o.replace('_', ' ')}\b", lesson)]
        if about_target and known:
            score += sign
            why.append(f"{exp['id']} {'supports' if sign > 0 else 'warns about'} {known[0]}: \"{exp['lesson'].rstrip('.')}\"")
        # b) the same direction from a similar room. Weak: other houses have other floor plans.
        elif moved and act["direction"] == d and sit["location_type"] in here:
            score += 0.5 * sign
            why.append(f"{exp['id']} ({exp['outcome']} going {d} from a {sit['location_type']})")
        # c) the room behind the door has led to a dining room before
        elif moved and sit["location_type"] in rooms and "dining room" in lesson:
            score += 0.5 * sign
            why.append(f"{exp['id']}: \"{exp['lesson'].rstrip('.')}\"")
    if any(r.replace("_", " ") in facts["notes"].lower() for r in rooms):
        score -= 2
        why.append("a note says that kind of room was already searched")
    return score, why


# ------------------------------------------------------------------------ 5. deciding
def _finish(observation, mission, facts, found, because):
    """Go home if asked to, otherwise stop and report honestly."""
    here = observation.get("location_id")
    reachable = (distance_to_start(facts, here) or 0) <= observation.get("actions_remaining", 99)
    if mission["finish"] == "return to start" and here != facts["start"] and not facts["return_failed"] and reachable:
        return {"action": "RETURN"}, f"{because} Going back to the start as asked."
    summary = f"{because} Visited: {', '.join(facts['visited']) or here}."
    if facts["seen"]:
        summary += f" Seen: {'; '.join(facts['seen'])}."
    if facts["notes"]:
        summary += f" Notes: {facts['notes']}"
    return {"action": "STOP_AND_REPORT", "report": {"found": found, "summary": summary}}, because


def _propose(observation, mission, priors, facts):
    """The rules, in order. The first one that applies wins. -> (action, reason, confidence, unknowns)"""
    here, detections, target = observation.get("location_id"), observation.get("detections", []), mission["target"]
    name = (mission["goal"] or "find ?").removeprefix("find ")
    unknowns = list(mission["missing_or_ambiguous"])
    if not target["label"]:
        return *_finish(observation, mission, facts, False, "The instruction does not say what to find."), 0.9, unknowns

    kinds = {d["det_id"]: classify(d, detections, target) for d in detections}
    # An "unclear" object that was already inspected here has to be judged on what we have.
    for det in detections:
        i = det["det_id"]
        if kinds[i] == "unclear" and (here, i) in facts["inspected"]:
            kinds[i] = "no" if det.get("partially_visible") else "match"
    matches = [d for d in detections if kinds[d["det_id"]] == "match"]
    unclear = [d for d in detections if kinds[d["det_id"]] == "unclear"]
    todo = [d for d in matches if (here, d["det_id"]) not in facts["photos"]]

    # Rule 1: photo done -> finish. (With two possible targets in this room, photograph both first.)
    if facts["photo_noted"] or (facts["photos"] and not (todo and any(l == here for l, _ in facts["photos"]))):
        return *_finish(observation, mission, facts, True, f"The {name} has been photographed."), 0.9, unknowns

    # Rule 2: nearly out of actions -> finish.
    too_few = f"Only {observation.get('actions_remaining')} actions left, too few to keep looking for the {name}."
    if not enough_actions(observation, mission, facts, moving=False):
        return *_finish(observation, mission, facts, False, too_few), 0.8, unknowns + [f"where the {name} is"]

    # Rule 3: the target is in view -> photograph it.
    if todo:
        det = todo[0]
        if len(matches) > 1:
            each = [" ".join(filter(None, [m.get("attributes", {}).get("color"), m["label"]])) + f" ({m['det_id']})" for m in matches]
            return {"action": "TAKE_PICTURE", "target": det["det_id"]}, \
                f"{len(matches)} objects fit \"{name}\": {', '.join(each)}. The instruction does not say which. A photo of " \
                f"each costs {len(matches)} actions and lets the user choose; starting with {det['det_id']}.", 0.5, \
                unknowns + [f"whether the user means {' or '.join(each)}"]
        return {"action": "TAKE_PICTURE", "target": det["det_id"]}, f"{det['det_id']} fits \"{name}\".", \
            round(det.get("confidence", 0.8), 2), unknowns

    # A plain cup beside a half-hidden saucer: the link only shows once both are inspected.
    if not unclear and target["anchor"] and any(right_kind(d, target) for d in detections):
        unclear = [d for d in detections if d.get("partially_visible") and d["label"] == target["anchor"]["label"]
                   and (here, d["det_id"]) not in facts["inspected"]]

    # Rule 4: something might be the target -> one action to inspect beats walking away and coming back.
    if unclear:
        det = unclear[0]
        what = "partly hidden" if det.get("partially_visible") else "an uncertain detection"
        hints = [e["id"] for e in priors if e["action"]["action"] == "INSPECT" and e["outcome"] == "success"]
        reason = f"{det['det_id']} ({det['label']}, confidence {det.get('confidence', '?')}) is {what}. Inspecting costs 1 " \
                 f"action; leaving and coming back would cost at least 2."
        if hints:
            reason += f" Inspecting paid off before ({', '.join(hints)})."
        extra = f"whether {det['det_id']} is the {name}" if right_kind(det, target) else f"what {det['det_id']} really is"
        return {"action": "INSPECT", "target": det["det_id"]}, reason, 0.6, unknowns + [extra]

    # Rule 5: a note says there is nowhere left to look -> finish.
    if facts["all_searched"]:
        return *_finish(observation, mission, facts, False, f"The {name} was not found in any place I was allowed to search."), \
            0.8, unknowns + [f"where the {name} is", "what is in the rooms I did not enter"]

    # Same as rule 2, but moving on also adds one step to the way back.
    if not enough_actions(observation, mission, facts, moving=True):
        return *_finish(observation, mission, facts, False, too_few), 0.8, unknowns + [f"where the {name} is"]

    glimpses = glimpses_of(observation, facts)
    untried = [d for d in exits_of(observation) if (here, d) not in facts["edges"] and (here, d) not in facts["blocked"]]

    # Rule 6: look before choosing between doorways, or before risking a forbidden room.
    if glimpses is None and here not in facts["explored"] and untried and (len(untried) > 1 or mission["avoid"]):
        reason = "No target in view and nobody has looked through the doorways here. Looking costs 1 action"
        reason += f" and shows whether one leads to the {' or '.join(mission['avoid'])}." if mission["avoid"] else " and avoids a blind guess."
        if any(e["action"]["action"] == "EXPLORE" and e["outcome"] == "success" for e in priors):
            reason += " " + ", ".join(e["id"] for e in priors if e["action"]["action"] == "EXPLORE" and e["outcome"] == "success") + ": looking first worked before."
        return {"action": "EXPLORE"}, reason, 0.8, unknowns + [f"what is through {', '.join(untried)}"]

    # Rule 7: take the most promising untried doorway that is allowed.
    forbidden = forbidden_exits(observation, glimpses, mission["avoid"])
    side_notes = [f"{d} is off limits ({why})." for d, why in forbidden.items()]
    note = observation.get("note", "").lower()
    if target["label"] in note and any(w in note and d in forbidden for w, d in DIRECTION_WORDS.items()):
        side_notes.append(f"A {name} may be visible in the forbidden room, but the restriction comes first.")
        unknowns.append("whether the one in the forbidden room is the one the user wants")
    for d in exits_of(observation):
        if (here, d) in facts["blocked"]:
            against = [e["id"] for e in priors if e["action"].get("direction") == d and e["outcome"] == "success"
                       and e["situation"]["location_type"] in guess_here(observation)]
            side_notes.append(f"{d} failed in this run ({facts['blocked'][(here, d)]})" +
                              (f", which outweighs {', '.join(against)} from other runs." if against else "."))
    options = sorted(((*score_exit(d, (glimpses or {}).get(d), observation, mission, priors, facts), d)
                      for d in untried if d not in forbidden), key=lambda o: -o[0])
    if options:
        score, why, d = options[0]
        lead = score - options[1][0] if len(options) > 1 else 1
        return {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": d}, " ".join([f"Go {d}: " + "; ".join(why) + "."] + side_notes), \
            round(min(0.8, 0.5 + 0.1 * max(lead, 0)), 2), unknowns + [f"whether the {name} is through {d}", f"whether {d} is unlocked"]

    # Rule 8: nothing new here -> walk back to the nearest room that still has an untried doorway.
    def off_limits(loc):
        """Forbidden doorways of a room, from what was seen there. Includes its signs, not just the glimpses."""
        if loc == here:
            return forbidden
        return forbidden_exits({"detections": facts["detections"].get(loc, [])}, facts["glimpses"].get(loc), mission["avoid"])

    def has_untried(loc):
        return any((loc, d) not in facts["edges"] and (loc, d) not in facts["blocked"] and d not in off_limits(loc)
                   for d in facts["glimpses"].get(loc, {}))
    path = path_to(facts, here, has_untried)
    if path:
        return {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": path[0]}, \
            " ".join([f"Nothing new to try here. An earlier room, {len(path)} moves back, still has an untried doorway."] + side_notes), \
            0.6, unknowns + [f"where the {name} is"]

    # Rule 9: only locked doors are left -> try one that was locked long ago once more. It may have been opened.
    def retry_doors(loc):
        return [d for a, d in sorted(facts["retry"]) if a == loc and d not in off_limits(loc)]
    path = path_to(facts, here, retry_doors)
    if path is not None:
        d = path[0] if path else retry_doors(here)[0]
        what = f"The way back to a locked door is {d}" if path else f"{d} failed earlier in this run ({facts['blocked'][(here, d)]})"
        return {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": d}, \
            f"Every other allowed doorway has been tried. {what}. That was at least {RETRY_AFTER} steps ago, so one more try " \
            "is worth an action.", 0.4, unknowns + [f"where the {name} is", "whether the locked door has been opened"]

    # Rule 10: nowhere left to look.
    return *_finish(observation, mission, facts, False, " ".join(
        [f"The {name} was not found and no allowed doorway is left to try."] + side_notes)), 0.7, unknowns + [f"where the {name} is"]


def decide(instruction, current_observation, prior_experiences, current_run_memory):
    """-> {"action", "reason", "confidence", "unknowns", "source": "rules" | "fallback"}
    Confidence is a hand-set estimate, not a measured probability."""
    mission = parse_mission(instruction)
    facts = read_memory(current_run_memory, current_observation.get("location_id"))
    action, reason, confidence, unknowns = _propose(current_observation, mission, prior_experiences, facts)
    source = "rules"
    problems = check_format(action, current_observation) + check_rules(action, current_observation, mission, current_run_memory)
    if problems:  # never act on a proposal that fails the checks
        action, reason = _finish(current_observation, mission, facts, False, f"Rejected {action}: {'; '.join(problems)}.")
        source, confidence = "fallback", 0.3
    return {"action": action, "reason": reason, "confidence": confidence, "unknowns": unknowns, "source": source}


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


def enough_actions(observation, mission, facts, moving):
    """After one more action, can we still walk back (if asked to) and report?"""
    back = 0
    if mission["finish"] == "return to start":
        back = (distance_to_start(facts, observation.get("location_id")) or 0) + (1 if moving else 0)
    return observation.get("actions_remaining", 99) - 1 >= back + 1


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
        # 2. repeating a move whose latest attempt failed here (one retry is allowed after RETRY_AFTER steps)
        if (here, d) in facts["blocked"] and (here, d) not in facts["retry"]:
            problems.append(f"{d} already failed here ({facts['blocked'][(here, d)]})")
    # 3. budget: keep enough to walk back and report
    if name not in ("RETURN", "STOP_AND_REPORT") and \
            not enough_actions(observation, mission, facts, moving=name == "MOVE_TO_ADJACENT_LOCATION"):
        problems.append("not enough actions left to walk back and report")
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
