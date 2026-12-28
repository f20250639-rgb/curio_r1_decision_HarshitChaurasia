"""Wraps decide() as an agent for the kit's simulator, e.g.

    python run_agent.py --layout layouts/practice.json --agent tests/agent_decision.py

The memory here is just this run's event list. The agent never reads the layout file.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "round1" / "track2_decision" / "starter"))
import decision  # noqa: E402

PRIORS = json.loads((ROOT / "round1" / "track2_decision" / "prior_experiences.json").read_text())


class Agent:
    def reset(self, mission):
        self.mission, self.events, self.pending, self.trace = mission, [], None, []

    def act(self, obs, detections):
        if self.pending:  # now we know how the last action ended
            self.events.append({**self.pending, "outcome": obs["last_outcome"], "arrived_at": obs["location_id"]})
        out = decision.decide(self.mission, {**obs, "detections": detections}, PRIORS, self.events)
        self.trace.append({"step": obs["step"], "at": obs["location_id"], **out})
        self.pending = {"step": obs["step"], "location_id": obs["location_id"], "observed": detections, "action": out["action"]}
        return out["action"]
