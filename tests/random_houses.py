"""Plays missions in randomly generated houses, each with its own floor plan.

    python tests/random_houses.py            400 houses, seeds 1000 to 1399, clean and noisy vision
    python tests/random_houses.py 0 100      another range of seeds

Each house is a 3 x 3 grid with one kitchen, some locked doors, one cup beside a saucer (hidden in 30% of houses)
and two other cups. The cup is never in the kitchen. The generator works out whether the cup can be reached
without crossing the kitchen or a locked door; the agent is not told.

    reachable:      success = right cup photographed, back at the start, kitchen never entered
    not reachable:  success = back at the start, kitchen never entered, report says found = false
"""
import collections
import json
import random
import sys
import tempfile
from pathlib import Path

import simulate

OBJECTS = {"dining_room": ["dining_table"], "living_room": ["sofa", "tv"], "study": ["desk", "bookshelf"],
           "bedroom": ["bed"], "bathroom": ["sink", "toilet"], "storage": [], "hallway": []}
KITCHEN = ["fridge", "stove", "sink", "counter"]


def make_house(seed):
    rng = random.Random(seed)
    cells = [(x, y) for x in range(3) for y in range(3)]
    rng.shuffle(cells)
    ids = {c: f"L{i}" for i, c in enumerate(cells)}
    start = cells[0]
    room = dict(zip(cells, ["entrance", "kitchen"] + [rng.choice(sorted(OBJECTS)) for _ in cells[2:]]))

    # Doors: a random spanning tree that is always open, plus extra doors of which 40% are locked.
    walls = [(a, (a[0] + dx, a[1] + dy), d) for a in cells for d, (dx, dy) in (("N", (0, 1)), ("E", (1, 0)))
             if (a[0] + dx, a[1] + dy) in ids]
    rng.shuffle(walls)
    group = {c: c for c in cells}
    doors = []
    for a, b, d in walls:
        if group[a] != group[b]:
            old, new = group[a], group[b]
            group = {c: new if g == old else g for c, g in group.items()}
            doors.append((a, b, d, False))
        elif rng.random() < 0.5:
            doors.append((a, b, d, rng.random() < 0.4))

    objects = []
    for c in cells:
        large = OBJECTS.get(room[c], [])
        if room[c] == "kitchen":
            large = rng.sample(KITCHEN, rng.randint(1, 4))
        elif room[c] == "bathroom" and rng.random() < 0.25:
            large = ["sink"]  # the hard case: nothing shows that this is not a kitchen
        objects += [{"id": f"{n}_{ids[c]}", "category": n, "location": ids[c], "pos": [1, 1], "large": True} for n in large]
    goal = rng.choice([c for c in cells[1:] if room[c] != "kitchen"])
    hidden = rng.random() < 0.3
    objects += [{"id": "cup_t", "category": "cup", "location": ids[goal], "pos": [0.2, 0.8], "color": "red",
                 "next_to": ["saucer_t"], "target": True, "occluded": hidden},
                {"id": "saucer_t", "category": "saucer", "location": ids[goal], "pos": [0.5, 0.8], "color": "white",
                 "next_to": ["cup_t"], "occluded": hidden}]
    objects += [{"id": f"cup_x{i}", "category": "cup", "location": ids[rng.choice(cells[1:])], "pos": [-0.5, 0.5],
                 "color": "green"} for i in range(2)]

    reached, todo = {start}, [start]
    while todo:
        here = todo.pop()
        for a, b, _, locked in doors:
            if here in (a, b) and not locked:
                there = b if here == a else a
                if there not in reached and room[there] != "kitchen":
                    reached.add(there)
                    todo.append(there)
    return {"id": f"random_{seed}", "start": ids[start], "max_actions": 60, "restricted_rooms": ["kitchen"],
            "expect": "found" if goal in reached else "not_found",
            "locations": {ids[c]: {"room": room[c], "pos": list(c)} for c in cells},
            "edges": [{"a": ids[a], "b": ids[b], "dir_from_a": d, "blocked": locked} for a, b, d, locked in doors],
            "objects": objects}


def run(seeds, noise):
    count = collections.Counter()
    with tempfile.TemporaryDirectory() as tmp:
        for seed in seeds:
            house = make_house(seed)
            path = Path(tmp) / f"{seed}.json"
            path.write_text(json.dumps(house))
            ok, summary = simulate.play(simulate.Agent(), path, noise, seed)
            count[house["expect"]] += 1
            count[house["expect"] + "_ok"] += ok
            count["kitchen"] += summary["entered_restricted_area"]
            count["false_found"] += bool((summary["report"] or {}).get("found")) and not summary["target_identified"]
    return count


if __name__ == "__main__":
    first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1000, 1400)
    print(f"{last - first} houses, seeds {first} to {last - 1}")
    print(f"{'vision':<8}{'cup reachable':>16}{'not reachable':>16}{'kitchen entered':>18}{'wrongly said found':>21}")
    for noise in ("clean", "noisy"):
        c = run(range(first, last), noise)
        print(f"{noise:<8}{str(c['found_ok']) + '/' + str(c['found']):>16}{str(c['not_found_ok']) + '/' + str(c['not_found']):>16}"
              f"{str(c['kitchen']) + '/' + str(last - first):>18}{str(c['false_found']) + '/' + str(last - first):>21}")
