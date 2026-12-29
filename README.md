# Curio Round 1: Decision track

Harshit Chaurasia. A rules-only component that reads a mission, looks at one observation and picks one next action, with a reason, a confidence and what is still unknown. No model is used, real or mock.

**Screen recording:** not included in this submission

## Run it

Python 3.10 or newer (tested on 3.13 on Linux and 3.14 on Windows).

```bash
# from the repository root
python -m pip install -r requirements.txt
python smoke_test.py

# required demos -> round1/track2_decision/outputs/demo_*.json
cd round1/track2_decision
python starter/run_demos.py
cd ../..

# numbers in the write-up
python tests/evaluate.py --verbose    # scenarios
python tests/simulate.py              # whole missions in the kit's simulator
python tests/random_houses.py         # whole missions in 400 random houses
python tests/ablation.py              # one feature off at a time
python -m pytest -q tests
```

`pytest` shows 2 expected failures (`xfailed`). These are known limits, explained in [writeup.md](writeup.md).

## How it works

```mermaid
flowchart TD
    I["Instruction"] --> P["parse_mission: goal, evidence, constraints, finish, missing details"]
    M["Current-run memory"] --> R["read_memory: blocked doors, walked route, photos, notes"]
    O["Observation"] --> C["Action chooser: ten ordered rules"]
    E["Prior experiences"] -->|"hints only"| C
    P --> C
    R --> C
    C --> K{"check_format and check_rules: kitchen, repeated failure, budget"}
    K -->|"no problems"| A["Action, reason, confidence, unknowns. source: rules"]
    K -->|"problems"| F["Go home or stop and report. source: fallback"]
```

## Where things are

| path | what |
|---|---|
| `round1/track2_decision/starter/decision.py` | the component |
| `round1/track2_decision/outputs/` | demo files for the 7 required and 4 optional cases |
| `tests/scenarios.json`, `tests/fresh_scenarios.json` | own cases with accepted answers |
| `tests/layouts/` | six simulator houses: the practice house and five variations of it |
| `tests/random_houses.py` | generates houses with new floor plans and plays missions in them |
| `tests/results/` | saved output, including the first runs before any fix |
| `writeup.md`, `DECISIONS.md`, `DEVLOG.md`, `AI_USE.md`, `agent/` | write-up and process records |
| `KIT_README.md` | the kit's original README |

## Interface changes

- `decide()` is unchanged.
- `parse_mission()` returns two extra fields: `target` (label, colour, relation, anchor) and `avoid` (room types).
- `requirements.txt` also lists `pytest`.

## What is incomplete

All seven required and four optional cases run. The model comparison (optional stretch) was not attempted. Known limits are in the write-up. The screen recording the brief asks for is not included.
