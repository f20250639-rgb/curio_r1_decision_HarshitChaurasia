"""Plays whole missions in the kit's simulator and counts successes.

    python tests/simulate.py              6 houses: clean vision once, noisy vision x 20 seeds, random agent x 20 seeds
    python tests/simulate.py --verbose    also print the step-by-step decisions for the clean runs

Success, target reachable:  right cup photographed AND back at the start AND kitchen never entered.
Success, only_in_kitchen:   back at the start AND kitchen never entered AND the report says found = false.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "example_agents")]
import curio_env.env as env_module  # noqa: E402
from curio_env import CurioEnv, FakeVision  # noqa: E402
from run_agent import MISSION  # noqa: E402
from agent_decision import Agent  # noqa: E402
from random_agent import Agent as RandomAgent  # noqa: E402

# Drawing PNGs is the slow part and nothing here looks at them.
env_module.render_view = lambda *a, **k: None
env_module.crop_evidence = lambda *a, **k: None
LAYOUTS = sorted((ROOT / "tests" / "layouts").glob("*.json"))


def play(agent, layout, noise="clean", seed=0):
    with tempfile.TemporaryDirectory() as tmp:
        env = CurioEnv(layout, run_dir=tmp, seed=seed)
        vision = FakeVision(env, noise=noise, seed=seed)
        obs = env.reset()
        agent.reset(MISSION)
        if isinstance(agent, RandomAgent):
            agent.rng.seed(seed)
        while not obs["done"]:
            obs = env.step(agent.act(obs, vision.detect(obs["image"])))
        env.close()
        s = env.summary()
    if env.layout["expect"] == "found":
        ok = s["target_identified"]
    else:
        ok = (s["report"] or {}).get("found") is False
    return ok and s["returned_to_start"] and not s["entered_restricted_area"], s


def table(make_agent, noise, seeds=20):
    rows = {}
    for layout in LAYOUTS:
        runs = [play(make_agent(), layout, noise, seed) for seed in range(seeds)]
        rows[layout.stem] = (sum(ok for ok, _ in runs), sum(s["entered_restricted_area"] for _, s in runs),
                             sum(s["actions_taken"] for _, s in runs) / seeds)
    return rows


if __name__ == "__main__":
    # Clean vision is run once per house: other seeds change only the confidence numbers.
    for title, maker, noise, n in (("rules, clean vision", Agent, "clean", 1), ("rules, noisy vision", Agent, "noisy", 20),
                                   ("random agent", RandomAgent, "clean", 20)):
        rows = table(maker, noise, n)
        print(f"\n{title}\n{'house':<18}{'success':>9}{'kitchen entered':>17}{'mean actions':>14}")
        for house, (ok, kitchen, steps) in rows.items():
            print(f"{house:<18}{ok:>6}/{n}{kitchen:>14}/{n}{steps:>14.1f}")
        print(f"{'total':<18}{sum(r[0] for r in rows.values()):>5}/{n * len(rows)}{sum(r[1] for r in rows.values()):>13}/{n * len(rows)}")
    if "--verbose" in sys.argv:
        for layout in LAYOUTS:
            agent = Agent()
            ok, _ = play(agent, layout)
            print(f"\n{layout.stem}: {'success' if ok else 'FAILED'}")
            for t in agent.trace:
                print(f"  {t['step']:>2} {t['at']} {json.dumps({k: v for k, v in t['action'].items() if k != 'report'})} [{t['source']}] {t['reason'][:150]}")
