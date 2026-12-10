# Agentic PSE Visualize

*Scientific figures, ISO 10628 flowsheets, manuscripts, prose inspection, and LaTeX, Quarto, Beamer, and Touying rendering for process systems engineering*

[![Validate PSE Visualize](https://github.com/agentic-pse/pse-visualize/actions/workflows/validate.yml/badge.svg)](https://github.com/agentic-pse/pse-visualize/actions/workflows/validate.yml)

**Agentic PSE Visualize** (`pse-visualize`) is the visualization, writing, prose
inspection, and document-rendering plugin in the Agentic PSE modular family. It
works standalone in any repository and interoperates softly with core `pse` and
`pse-sources` when installed through the shared hash-locked `plugin/kit/`
agreement.

![ISO 10628 process-symbols gallery](plugin/assets/visualize/process-symbols/gallery.png)

## Feature packs and skills

| Pack | Skills (`pse-visualize:<skill>`) |
|---|---|
| `figures` (always on) | `plot`, `tikz`, `flowsheet` |
| `documents` | `write`, `prose`, `latex`, `quarto` |
| `slides` | `beamer`, `touying` |

## Install

### Claude Code

```bash
claude plugin marketplace add https://github.com/agentic-pse/pse-visualize.git
claude plugin install pse-visualize@pse-visualize
```

### Codex

```bash
codex plugin marketplace add https://github.com/agentic-pse/pse-visualize.git
codex plugin add pse-visualize@pse-visualize
```

### Antigravity

```bash
git clone https://github.com/agentic-pse/pse-visualize.git
agy plugin install ./pse-visualize/plugin
```

### Any Agent / IDE (`SKILL.md` + `AGENTS.md`)

```bash
git clone https://github.com/agentic-pse/pse-visualize.git
cd pse-visualize
python3 install.py --target ~/.local/share/pse-visualize
# Or install selected packs in flat layout:
# python3 install.py --layout flat --target ~/.claude/skills --packs figures,documents,slides
```

## Documentation

- [Install and use Agentic PSE Visualize](plugin/README.md)
- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Plugin contributor guide](docs/CONTRIBUTING.md)
