# Recordings

Demo mode replays these. Each file is a real conversation with Claude, recorded with:

```
uv run sk record            # every scenario
uv run sk record priya sam  # just these
```

Recording needs `ANTHROPIC_API_KEY` in `.env` and costs a few pence. The prompts and tools change
between tags, so each tag has its own recordings. If a recording uses a tool the current code no
longer has, demo mode refuses to play it and asks you to re-record.
