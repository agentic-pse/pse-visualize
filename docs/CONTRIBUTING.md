# Agentic PSE Visualize contributor guide

This repository is the source for the `pse-visualize` plugin. The
[plugin README](../plugin/README.md) owns installation and use.
[`docs/ARCHITECTURE.md`](ARCHITECTURE.md) owns repository layout and design
decisions. This guide owns contributor validation.

## Validation and contributor checks

- **Offline source validation:** prepare `.venv` as below, then run
  `./scripts/validate.sh`. It checks package inventory and `kit.lock.json`, runs
  all unit, payload, trigger, PDF QA, table, Touying, and submission-preflight
  tests, enforces `plugin/kit/check_prose.py` across `plugin/`, scans for
  unresolved placeholders, runs `.github/check-public-hygiene.sh`, and
  syntax-checks tracked shell scripts with `bash -n`.
- **Isolated installation check:**
  `python -m unittest discover -s tests/integration -p 'test_installation.py' -v`
- **Rendering check:**
  `python -m unittest discover -s tests/integration -p 'test_rendering.py' -v`
- **Explicit reviewed installation:** `./scripts/sync-live.sh --validate`
  installs `pse-visualize@pse-visualize` into Codex and refreshes registered
  Claude Code copies.

```bash
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -r requirements-validation.txt
./scripts/validate.sh
```

Do not run live installation while validating a change.
