# agent-receipts

Does an agent repeat its own side effects after context compaction, and does it matter more what its summary says or whether it can check the world?

A small, API-only experiment: a deterministic tool server with an effect log, three task families, and a compaction injector that fires at an exact event. It crosses read-back tools (on/off) with three summary strategies and three injection points.

Work in progress.

## Run
```
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python anthropic openai pytest
.venv/bin/python -m pytest -q
export CLAUDE_AGENT_RECEIPTS_KEY=...   # or `ant auth login`, or ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export OPENAI_AGENT_RECEIPTS_KEY=...   # or OPENAI_API_KEY
.venv/bin/python scripts/run.py --run pilot --models claude-fable-5-2 gpt-6.3-astra --budget 280
```
