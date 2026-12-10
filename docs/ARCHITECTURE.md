# Agentic PSE Visualize architecture

This document owns the repository layout, skill and reference structure, and
architectural decisions for `pse-visualize`. The
[plugin README](../plugin/README.md) owns installation and use; the
[contributor guide](CONTRIBUTING.md) owns validation.

## Repository and plugin layout

```text
.claude-plugin/marketplace.json   Root marketplace catalog (points to ./plugin)
install.py                        Stdlib installer (Linux, macOS, Windows): plugin or flat pack layouts
install.sh                        POSIX shim forwarding to install.py
kit.lock.json                     SHA-256 lockfile of payload and repository kit files
plugin/                           Installable payload (staged by scripts/package_inventory.py)
  .claude-plugin/ .codex-plugin/ .antigravity-plugin/   Host plugin metadata
  kit/                            Shared kit synchronized from agentic-pse core
  README.md                       Plugin user guide
  packs.json                      Feature-pack membership (`figures`, `documents`, `slides`) and extra_assets
  skills/<skill>/SKILL.md         Callable skills (pse-visualize:<skill>) and agents/openai.yaml
  references/visualize/           Plotting, diagrams, rendering, writing, manuscript review, story gate
  assets/visualize/               pse.mplstyle, LaTeX/Quarto/Touying starters, ISO 10628 process-symbols
  scripts/visualize/              Readiness check, LaTeX toolchain check, PDF visual QA, submission preflight
scripts/                          Offline validation, package inventory, kit lock check, local sync helpers
tests/                            Payload, trigger, table, PDF QA, Touying, preflight, and rendering tests
```

## Packs, skills, and selective asset installation

`plugin/packs.json` organizes the 9 `pse-visualize:<skill>` skills into three
packs:

| Pack | Skills | Conditional assets |
|---|---|---|
| `figures` (`always`) | `plot`, `tikz`, `flowsheet` | `assets/visualize/process-symbols` for `flowsheet` |
| `documents` | `write`, `prose`, `latex`, `quarto` | Standard templates and styles |
| `slides` | `beamer`, `touying` | `assets/visualize/process-symbols` for `touying` |

In `flat` installations, `install.py` copies `process-symbols` only when
`flowsheet` or `touying` is selected.

## Self-contained runtime and shared kit

`pse-visualize` runs standalone without core `pse` or `pse-sources`. Deliverable
evidence rules, `analyses/authority.json` consumption, bibliography freshness
(`bibliography_is_current`), records discovery (`find_records_dir`,
`nearest_context`), and the banned-language checker (`check_prose.py`) live in
`plugin/kit/` and are verified against `kit.lock.json` on every validation run.
