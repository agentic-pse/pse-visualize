# Banned language

This is the PSE ban list for vague agent language. A listed word is banned in
agent-authored prose, issues, review reports, notebooks, and manuscripts when
it hides a concrete scientific or engineering meaning.

Use the actual actor, action, object, state, quantity, file, evidence, or
claim instead.

The list does not apply to exact code identifiers, official filenames, product
names, quotations, source titles, genuine domain terms such as contact
mechanics, or a sourced project term in `GLOSSARY.md`. A Markdown link target
in `[text](target)` or `[id]: target` counts as a filename or URL; the link
text is still prose. When a listed word is necessary, state its concrete
meaning.

## Current entries

Writing-tell advisories draw on KalarisLabs' unslop-academic-writing skill (MIT).

| Avoid when used vaguely | Use instead |
|---|---|
| `artifact` | The actual file, result table, figure, or document name |
| `contract` | The exact callable, command, invariant, equation, requirement, check, or agreement |
| `acceptance specification`, `receipt`, or `criterion table` in ordinary analysis | The actual inputs, method, returned values, statistics, numerical diagnostics, uncertainty, and named authoritative limit |
| `schema` as a catch-all | The exact columns, fields, units, relationships, or file structure |
| `manifest` as a catch-all | The exact inventory, index, provenance file, or official filename |
| `API` as a catch-all | The exact callable, command, or input/output interface |
| `regression`, `regressions`, or `regressed` for a software check | `persistent behavior check` or `previous-failure check`; retain regression for statistical regression and fitting, marked by a qualifier just before it (statistical, parameter, joint, coupled, linear, nonlinear, least-squares, weighted, orthogonal, ridge, Bayesian, logistic, polynomial, multivariate, simultaneous) or a fitted quantity just after it (parameters, coefficients, model, fit, analysis, estimation, objective, targets, weights, residuals, figures, campaign, study, designs, coordinates, data, observations, -based, against, onto), or a sentence that names fitted data or quantities (parameters, coefficients, constants, data, fit, residuals, least squares, measurements, observations, experiments, isotherms, correlations, R²) and no software object; test, suite, or check after it, or a software object in the sentence (test, CI, commit, refactor, bug, build, release, code, version, patch, parser, merge, script, tool, export, or after an update), keeps the software sense |
| a `flag`, `status`, or `route` presented as a scientific result | The returned value, stopping point, diagnostic, numerical behavior, or unresolved question; retain a process, synthesis, reaction, separation, recovery, catalytic, named industrial-chemistry (e.g. Haber-Bosch, Fischer-Tropsch), or X-based route |
| `orchestration` | The actual calls or sequence of operations |
| `pipeline` as a catch-all | The named steps; retain `data pipeline` when it is the established scientific object |
| `context` as a catch-all or phase name | `scientific context`, `repository context`, `task context`, or the exact constraint |
| `robust` or `robustness` without a failure case | The failure handled and the evidence that it is handled; robustness to, against, or under a named perturbation states its failure case, and robust optimization, control, estimation, statistics, stability, design, and analysis are domain terms |
| `scalable` or `scalability` without a measured range | The tested size or range and the measured behavior |
| `production-ready` | The actual deployment, validation state, and limitations |
| `future-proof` | The supported versions, assumptions, and upgrade condition |
| `seamless` | The actual transition, state change, or error behavior |
| `delve` into a topic (advisory) | State what you measured, compared, or examined. |
| Figurative tapestry, landscape, or realm, such as `a rich tapestry of`, `ever-evolving landscape`, or `in the realm of` (advisory) | Name the system, field, or components. |
| `plays a pivotal role`, `underscores the importance of`, `sheds light on`, or `paves the way` (advisory) | State the mechanism, consequence, finding, or enabled step. |
| Decorative `unlock`, `harness`, `empower`, or `leverage` in any inflected form, such as “harness the power of”, “savings unlocked by”, or “to leverage existing data” (advisory) | State what you used or what the result enables. |
| Promotional `powered by` or `powers`, such as “a framework powered by machine learning” (advisory) | Name the method, model, or component and what it computes. |
| Promotional `beating` of a baseline, prior work, or other models, methods, or correlations, such as “beating the state of the art” (advisory) | Report the metric, the comparison case, and the size of the difference. |
| `untapped` (advisory) | State the quantity, resource, or gap, and the evidence that it is unused. |
| Vague `levers`, such as “levers for improvement” (advisory) | Name the variables or design choices and their effect. |
| Promotional `showcase`, `boast`, or `garner` (advisory) | State what the evidence shows, what the material has, or what was received. |
| `myriad` or `plethora` (advisory) | Give the count or name the members. |
| Vague `multifaceted`, `holistic`, or `meticulous` (advisory) | Name the factors, scope, or procedure. |
| `groundbreaking`, `revolutionary`, `cutting-edge`, `paradigm shift`, or unsubstantiated unprecedented (advisory) | State what changed and give the comparison that supports it. |
| `it is important to note that`, `it is worth noting that`, or `it should be noted that` (advisory) | Delete the lead-in. |
| `significant` or `significantly` for emphasis (advisory) | Give the magnitude, or report the test and statistic for a statistical claim. |
| Chat residue such as `Certainly!`, `I hope this helps`, or `Here is a revised version` (advisory) | Delete it. |
| Stacked hedges such as `may potentially` (advisory) | Keep one hedge that fits the evidence. |
| `not only … but also` (advisory) | State both points directly. |
| Sentence-initial `Moreover`, `Furthermore`, or `Additionally` (advisory) | Delete the opener or state how the sentences relate. |

The checker reports advisory rows where the pattern is specific enough to
detect; uncoded examples require editorial judgment.

Literal senses of the promotional words stay clean: a test or wiring harness,
leverage in statistics or mechanics, a physical power source (electricity,
steam, solar, wind, grid, nuclear, battery, heat, fuel, gas, turbine, motor,
engine) or the powers of a quantity, beat frequency and acoustic beating, and
the lever rule or a mechanical lever.

## Naming test

Before naming a durable file, class, test, record, or glossary entry, require
either a domain source that uses the term with that meaning or the quantity,
equation, or operation itself. Record the meaning, source, and scope as a
sourced entry in the project glossary format;
a rule with its own scope, exceptions, or other writing information belongs in
that reference's prose avoid rules table, not in a vocabulary entry. Setup moves
only exact mappings and reports every row retained in place and why. An
invented label with no source remains an Audit finding; repetition does not
establish meaning.

For genuine domain terms, product names, and source titles that resemble a
listed word, retain a sourced glossary entry rather than weakening a rule.
The checker exempts quoted passages, fenced code, exact inline identifiers
and filenames, and sourced glossary terms within their declared scope, and it
applies glossary synonym-avoids and the prose avoid rules table, including
scoped exceptions. Mark exact identifiers and official filenames as inline
code; a filename-like word in ordinary prose does not establish an exemption.
State a concrete meaning using “term means …” or “term: …” when the word itself
is necessary.

Internal identifiers use the advisory reader-facing identifier check. Visible monospace labels and hashes remain inspectable there; the literal terminology exemptions above are unchanged. The check also reports raw `snake_case` names and multi-hump `CamelCase` class names outside code in prose, slides, and text extracted from a PDF; chemical formulas, units, math subscripts, URLs, and named software or surnames are not identifiers.
