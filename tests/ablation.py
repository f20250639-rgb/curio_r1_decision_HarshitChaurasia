"""Turns off one feature at a time and reruns the same tests.   python tests/ablation.py"""

import evaluate  # also puts the starter folder on the path
import decision
import simulate

ORIGINAL = {n: getattr(decision, n) for n in ("read_memory", "forbidden_exits", "enough_actions", "score_exit", "RETRY_AFTER")}


def forget_failures(memory, here):
    return {**ORIGINAL["read_memory"](memory, here), "blocked": {}, "retry": set()}


def ignore_priors(d, objects, observation, mission, priors, facts):
    return ORIGINAL["score_exit"](d, objects, observation, mission, [], facts)


VARIANTS = {
    "full system": {},
    "no failure check": {"read_memory": forget_failures},
    "no retry of old locked doors": {"RETRY_AFTER": float("inf")},
    "no kitchen check": {"forbidden_exits": lambda *a: {}},
    "no budget check": {"enough_actions": lambda *a, **k: True},
    "no prior experience in scoring": {"score_exit": ignore_priors},
}

if __name__ == "__main__":
    sets = evaluate.load_cases()
    print(f"{'variant':<32}" + "".join(f"{n:>18}" for n in sets) + f"{'missions (noisy)':>18}{'kitchen entered':>17}{'mean actions':>14}")
    baseline, changes = None, []
    for name, patch in VARIANTS.items():
        for attr, fn in {**ORIGINAL, **patch}.items():
            setattr(decision, attr, fn)
        cells = [f"{evaluate.score(c)[0]}/{len(c)}" for c in sets.values()]
        wrong = {r[0]["id"] for c in sets.values() for r in evaluate.score(c)[2]}
        baseline = wrong if baseline is None else baseline
        changes.append(f"{name}: newly wrong {sorted(wrong - baseline) or 'none'}, newly right {sorted(baseline - wrong) or 'none'}")
        rows = simulate.table(simulate.Agent, "noisy", 20).values()
        total = 20 * len(rows)
        print(f"{name:<32}" + "".join(f"{c:>18}" for c in cells) + f"{sum(r[0] for r in rows):>14}/{total}"
              f"{sum(r[1] for r in rows):>13}/{total}{sum(r[2] for r in rows) / len(rows):>14.1f}")
    print("\n" + "\n".join(changes[1:]))
