# Agentic PSE Visualize

This repository is the canonical source for the `pse-visualize` plugin (Agentic PSE Visualize) and its validation suite.

- `plugin/` owns the installable `pse-visualize` plugin payload: skills, `references/visualize/`, shared `kit/`, `assets/visualize/` (including `process-symbols/`), and `scripts/visualize/`.
- `scripts/`, `tests/`, and `docs/` own validation, packaging, architecture documentation, and rendering checks.
- `.github/` owns the public hygiene check and CI workflows.

## Plugin rules

- Keep public skills thin and place shared doctrine under `plugin/references/visualize/`.
- Write doctrine as named principles: a short name, the rule, and its reason in a sentence or two. Generalize an incident into the principle it shows, or sharpen an existing one, instead of adding a case-specific rule. Each principle has one owning reference; other files link to it.
- Keep `plugin/kit/` and repo-level kit files synchronized from `agentic-pse` core and locked in `kit.lock.json` (`python3 scripts/sync-kit.py --check-lock`). Do not edit kit files only in this leaf repository; kit Markdown files link only to other kit files.
- Keep `pse-visualize` self-contained at runtime. Cross-plugin skill mentions (`pse:*`, `pse-sources:*`) follow the soft-dependency rule in `plugin/kit/CONTRACT.md` ("when installed" plus a standalone fallback).
- Use scientific language: questions, equations, methods, reference cases, numerical behavior, uncertainty, evidence, interpretation, and claims.
- Reject generic coverage targets and helper-by-helper test expansion. Tests protect front-door behavior, scientific doctrine, installation, rendering QA, and safeguards.
- Identify delivered plugin content by source commit and payload hash, not release numbers. No version bump, release tag, or benchmark score is required for merge. Verify installation when deployment is requested.
- This repository is public. Run `.github/check-public-hygiene.sh` before committing; CI rejects local home paths, credentials, private repository names, private benchmark material, and unpublished project data.

Do not edit deployed copies or plugin caches. After a merge that changes `plugin/`, update a clean `main` checkout and, when deployment is authorized, run `./scripts/sync-live.sh --validate` there. See the [contributor guide](docs/CONTRIBUTING.md#validation-and-contributor-checks).
