# Cross-plugin shared agreement

This file defines the repository files, settings, and evidence rules shared across the Agentic PSE plugin family. Copies of `kit/` are hash-locked across plugins and link only within `kit/`, including [banned language](BANNED.md).

## Plugins

Three plugins use skill prefixes matching their repository names:

- `pse` (`pse:<skill>`): setup, source evaluation, numerical diagnosis, study design, implementation, analysis, independent review, practice audits, IDAES conventions, and retained datasets.
- `pse-visualize` (`pse-visualize:<skill>`): plots, LaTeX and Typst diagrams, flowsheets, articles, Quarto views, slide decks, posters, scientific writing, and prose inspection.
- `pse-sources` (`pse-sources:<skill>`): citation and retraction verification, bibliography sync, Zotero evidence and PDF transcription, and figure digitization.

**Soft-dependency rule:** no plugin requires another at runtime. Every mention of another plugin's skill must say `"when installed"` on the same line and state the fallback when absent.

## Records

Project records live in `docs/pse/`, falling back to legacy `docs/scientific/`. Only `pse:setup` writes or migrates records and managed instruction blocks; companion plugins read them read-only.

Shared `CONTEXT.md` keys:

- `repository role: analysis | tool | hybrid`
- `agent role: <role>` (with optional responsibility lines)
- `workflow rigor: advisory | gated` (default `gated`)
- `prose gate: off | advisory | block`
- `source/data adoption: none | zotero | project-data`
- `bibliography export: <export.bib>`
- `pse packs: <csv>`, `pse include skills: <csv>`, `pse exclude skills: <csv>`
- `instruction targets: none`

Shared project records:

- `## Prose avoid rules` in `CONTEXT.md` (`Avoid`, `Prefer`, `Meaning`, `Scope`, `Exceptions`, `Evidence`).
- Root `GLOSSARY.md` and local glossaries in `GLOSSARY-MAP.md` (`Source:`, optional `Scope:`), enforced alongside [banned language](BANNED.md).
- Numbered decision records in `docs/pse/decisions/` (`0001-<slug>.md`).
- Standing editorial decisions, label or numerical approvals, and venue limits in `docs/pse/writing/STYLE.md`.

## Analysis authority

Enrolled studies list reportable outputs in `analyses/authority.json` (`"schema": 1`). Per study ID, consumers read `root`, `current` (logical keys to exact repository-relative file paths, `intended_use`, `review` locator, optional `inputs`, and Git-blob `fingerprint`), `supporting` (`path` and `reader`), and optional `legacy_output_roots`.

Deliverables report only `current` keys (after independent review and investigator promotion under `gated` rigor) and never read `.pse-runs/`. Resolve keys via `check_analysis_authority.py resolve --study <id> --key <key>` when `pse` is installed; otherwise read the `current` entry directly, require the target file to be clean in Git, and report the `fingerprint` as unverified.

## Deliverable evidence rules

### Evidence guard

Summarized or revised claims preserve their evidence's subject, population and subset, conditions, evidential role (`fitted`, `withheld`, or `independent`), comparator, statistic, numbers, uncertainty, and domain boundary. Test quantifiers and certainty verbs against the least supportive case. Compare like with like: vary one factor or state what else changed, on the same product, accounts, and cost basis.

### Methods reproducibility

Print governing equations in calculation order with model inputs, outputs, units, conventions, software and version, parameter origins and fitted ranges, fit objectives with weights and exclusions, optimization form (and local versus global optimum), solver stopping tolerances, and cost basis with battery limits. Readers check derivations from the text; the open deposit regenerates every displayed number.

### Comparison reconciliation

For each central comparison, the quantity, phase, case set, basis, model and settings, statistic, and population read from the caption and table or figure alone must match the main text, Methods, and companion deliverables reusing those observations.

### Fitness for purpose

Compare numerical differences with measurement uncertainty, parameter standard error, printed precision, or the decision at stake. Differences that leave reported values at printed precision, conclusions, and decisions unchanged are immaterial: note them once in the run record if needed, and exclude false precision, bikeshedding, and gold-plating from deliverables.

### Claim verdicts

Evaluate each claim or component individually. Record gates as **pass**, **decisive miss**, or **unresolved** against a limit with a named physical, statistical, or numerical origin. State verdicts as **Supported** (established by evidence), **Not supported** (falsified by evidence), or **pending** (unresolved evidence prevents a decision).

## Bibliography

When writing is enabled, the committed BibTeX snapshot lives at `docs/pse/latex/references.bib` (or `docs/scientific/latex/references.bib`), synced one-way without local attachment paths and never hand-edited. Non-exported software, deposit, and dataset records live in `docs/pse/latex/software_references.bib`. When `CONTEXT.md` declares `bibliography export: <export.bib>`, fresh means `references.bib` is byte-equal to that export.

## Dataset convention

Retained datasets live in Git beside their readers as:

- **Tier 0 (self-describing CSV):** one single-source CSV with unit suffixes on numeric headers (`T_K`, `P_kPa`, `w_MEA_kg_per_kg`) and `source_*` provenance columns.
- **Tier 1 (`dataset.toml`):** `schema = 1`, `id`, `basis`, `[sources.<key>]` (`kind`, `citation`), `[[files]]` (relative `path`, `sha256`), `[columns.<name>]` (`unit`, optional `uncertainty` and `censor`), and optional `[origin]` (`repository`, `commit`, `path`) for locked copies. Multi-source CSVs carry `source_key`.

Core's stdlib `check_dataset.py` validates `dataset.toml` inventories and Tier 0 CSVs when `pse` is installed.
