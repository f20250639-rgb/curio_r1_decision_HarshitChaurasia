# Agent setup

## Tools
- Agent and model: Claude (Claude Opus 5.6) in the Claude app, working in its own cloud workspace and pushing to this repository through the GitHub connection.
- Editor and extensions: GitHub Codespaces. TODO (Harshit): list any extensions you used.
- Python version: 3.13 in the agent's workspace. TODO (Harshit): run `python --version` in your Codespace.

## Recreate the environment

```bash
git clone https://github.com/f20250639-rgb/curio_r1_decision_HarshitChaurasia
cd curio_r1_decision_HarshitChaurasia
python -m pip install -r requirements.txt
python smoke_test.py
python -m pytest -q tests
```

## Agent instructions and config
No project rules file or custom configuration was written for the agent. The instructions were the chat messages, the two task PDFs and the kit. Claude's built-in system prompt is not visible to the user.

## Logs
TODO (Harshit): export the unedited chat into `agent/logs/`, for example `2026-12-28_decision.md`.

## Screen recording
TODO (Harshit): add link
