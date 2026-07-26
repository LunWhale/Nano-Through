# Contributing

Thank you for considering maintaining Nano-Through.

## Priorities

1. First-call generation quality for **single-component** hidden completion
2. Provider adapters that do not burn budget on silent retries
3. Honest metrics and contracts (never mark topology failures as success)
4. PSD blend-mode / clip-to fidelity
5. Tests and docs for failure modes

## Dev setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Please avoid

- Marketing language that claims production readiness
- Padding layer presets to inflate counts
- Auto-retry loops without hard budgets
