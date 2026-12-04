# Scientific writing

These conventions describe how established physical-engineering papers are built. A venue requirement or [standing editorial decision](manuscript-review.md#standing-editorial-decisions) overrides a convention, and a paper departs from one when its argument needs it. See [Sources](#sources) and apply [fitness for purpose](numerical-testing.md#fitness-for-purpose).

## Argument

- **Rule of One** (Mensh and Kording 2017, Rule 1): a paper argues one central contribution, and the title names it without numerical results.
- **Outline from the displays** (Whitesides 2004): plan the equations, figures, and tables first, ordered by importance, then write the text that explains them.
- **Findings first** (Mensh and Kording 2017, Rule 7): organize results as a chain of supported claims. Introduce each result before showing it, then interpret it.
- **A conditions table and a result plot** (ACS Guide 2.1.3, 4.1, 4.2): give every study that runs inputs to outputs a conditions table and a result plot. Put inputs on $x$ and outputs on $y$ in an X–Y plot. Each results paragraph poses the question, points to the displays, and ends with the finding and only the numbers the claim rests on. Use [fitness for purpose](numerical-testing.md#fitness-for-purpose) to decide which values belong in the paper. Meet venue page limits by cutting words while keeping the displays.
- **An archival finding, not design data** (Andrews 2011; Zimmermann et al. 2020): a paper earns its place by a finding and its consequence. Values reported without interpretation read as an engineering report.

### Fixing a review finding

Change the claim itself: narrow its subject, reframe it, cut it, or move supporting detail to a table row, figure, or the supplement with one pointer (including details added at a referee's request, citing that location in the response). Keep a qualifier only when the claim would be false without it. Before adding text, find where the point already appears; state it once and point to it where needed. When a deck or highlights reuse the text, fix the claim at its owner and update copies from there.

### Emphasis in proportion

Give each point the weight it carries in the paper's one contribution. Check for three forms of disproportion:

- **Misplaced emphasis** gives a minor finding or method detail undue weight in the abstract, highlights, a first or last sentence, or a display.
- **Repetition** states one point in several places; apply [Fixing a review finding](#fixing-a-review-finding).
- **Caveat endings** leave a section or caption on a limitation. Give the necessary condition with the claim and close on the finding.

Project records keep all computed results; the main text carries what the central claim rests on. Describe completed work as completed and reserve future work for what remains to be done.

## Methods reproducibility

**Methods reproducibility** (Goodman, Fanelli, and Ioannidis 2016) means giving enough detail about procedures and data that the same calculation could be exactly repeated with the same data and tools. Readers must be able to check reported numbers and rework derivations from the printed mathematics. Name the software and version (ACS Guide 2.3.8). Present governing relations as compact displayed equations in calculation order, from inputs to results, including any fit objective and optimization problem. As in a degrees-of-freedom analysis, state each model's inputs and outputs, including handoffs. Printed equations must match the code, with consistent units and [notation](#equations-quantities-and-units).

- **Standard tool or contribution:** print what is new or chosen in this work and cite standard expressions at their source. A common model needs its name, form, and citation; a model that is the paper's contribution is formulated in full with every parameter printed.
- **Good reporting practice for property models** (Bazyleva et al. 2021, IUPAC): print every parameter with its units, origin, and fitted range, plus check values computed from the printed parameters.
- **The fit is part of the formulation** (Anderson, Abrams, and Grens 1978; Thol et al. 2019): state the objective, residuals, and weights, and every data set used, withheld, or excluded, applying the same exclusions to every model compared.
- **Problem statement in standard form** (Biegler 2010): an optimization or design study states its given data, decisions, objective, and constraints once, with problem size and solver, and states whether the optimum is local or global.
- **Numerical accuracy** (Journal of Fluids Engineering numerical-accuracy policy; Celik et al. 2008; Andrews 2011): give accuracy evidence suited to the reported quantity — a prediction stable under refinement or, when the error itself is the result, its measured convergence. Keep accuracy detail in proportion: the main text names the solver, its stopping tolerance where the algorithm has one, and the stability method, and says in one sentence how convergence was checked. Move residuals, verification checks, and identities that hold by derivation to the supplement or deposit only when a reader needs them ([fitness for purpose](numerical-testing.md#fitness-for-purpose)). Name the property method, unit models, and correlations a simulator used, and show that operating conditions lie within their validity ranges.
- **Paper and deposit carry different halves** (Buckheit and Donoho 1995; National Academies 2019): the paper carries the argument and formulation, the deposit regenerates every number, and neither substitutes for the other. For a model, the deposit holds software and version, configuration and parameters, inputs and outputs, and the numbers behind every figure and table as open text files (ACS Guide 3.1.5). Name the standard met instead of using the bare word "reproducible".
- **Transferred values and assumptions:** identify every transferred parameter, analogue, correlation, or property value by name, source, exact locator, and applicability; state when transfer to the present system is an assumption.
- **Define before results:** define every objective, constraint, operating domain, and comparison method before its result or sensitivity appears. Give the rationale for fixed sensitivity cases, selected designs, reference conditions, and reported optima when not self-evident.
- **Sensitivity versus uncertainty** (Saltelli et al. 2019): keep them distinct; one-at-a-time variation shows local leverage, not overall uncertainty, in a nonlinear model.
- **Cost basis and battery limits** (NETL 2021; Rubin et al. 2013): give every cost its currency and year, estimate class, capital-cost level, real or nominal financing, scope, and reference plant. Set the **boundary before the metric**: define scope and battery limits first and match the metric to them.
- **Conventions and failed states:** state phase-volume, composition-basis, standard-state, sign, unit, and normalization conventions explicitly instead of saying only that source conventions were retained. Identify operating conditions associated with large errors, failed checks, rejected states, and non-evaluable cases when they constrain interpretation.

A referee request for reconstruction or a worked example often points to a missing step in the text, even when data and code are available.

### Example: heater operating cost

For a steady single-phase electric heater with specified inlet and outlet temperatures $T_{\mathrm{in}}$ and $T_{\mathrm{out}}$ (K), the property model uses constant specific heat capacity $c_p$ (kJ/(kg K)):

$$
\Delta h = c_p(T_{\mathrm{out}}-T_{\mathrm{in}}). \tag{1}
$$

The enthalpy rise $\Delta h$ (kJ/kg) is the **property-model output** and a **heater input** alongside mass flow $\dot m$ (kg/s). The heater outputs the thermal duty $\dot Q$ (kW):

$$
\dot Q = \dot m\,\Delta h. \tag{2}
$$

With electrical-to-thermal efficiency $\eta$ (dimensionless) and electricity price $p_e$ (2024 USD/kWh), the reported operating cost rate $\dot C$ (2024 USD/h) follows from Eq. (2):

$$
\dot C = p_e\,\dot Q/\eta. \tag{3}
$$

## Equations, quantities, and units

- **Mathematics is prose** (Mermin 1989; Knuth, Larrabee, and Roberts 1989): read every displayed equation as part of its sentence, number it in order of first appearance, and cite it by phrase as well as number. End punctuation follows the venue (some require it, Mermin 1989; others forbid it, ACS Guide 5.4.2).
- **Symbols in equations, words in prose** (ACS Guide 5.4.2): prefer single-letter symbols with subscripts in equations, keeping multi-letter abbreviations in prose. Define symbols in words ("where $T$ is temperature", not "$T$ = temperature").
- **Numbers in print, not in code** (ACS Guide 5.4.1, 5.4.2): write $2.4 \times 10^{-3}$, not `2.4e-3`; a multiplication sign, not an asterisk; 8000, not `8k`. In LaTeX use `\num{2.4e-3}` ([selected defaults](../visualize/latex-layout-and-qa.md#selected-defaults)). Printed digits claim precision: 25.0 °C is not 25 °C.
- **One notation for one thing** (Halmos 1970): one meaning per symbol across main text and supplement, defined at first use, matching the nomenclature list.
- **Quantity calculus** (BIPM SI Brochure 2019; NIST SP 811; IUPAC Green Book): a physical quantity is a number times a unit, so physical laws hold in any units. An empirical correlation states the unit of every variable, inside the equation as in $\ln(p/\mathrm{kPa})$ or immediately after it, per the venue. Attaching a qualifier to the quantity rather than the unit is the SI/IUPAC convention; it yields to venues that accept forms such as "10 wt %".
- **Uncertainty statements** (JCGM GUM 2008; NIST TN 1297): specify whether a measurement uncertainty is standard or expanded with its coverage factor and justified sources. Describe a numerical error estimate by its construction, assumptions, and scope. Digits follow the uncertainty, retaining extra digits only for parameters a reader must reproduce.

## Data, code, and software

- **Disclose, share, cite** (TOP Guidelines; FAIR 2016; FAIR4RS 2022): the availability statement names the archived version that produced the numbers, preferably with a persistent identifier, or explains why data cannot be shared. Release versions and a venue-requested public repository link belong there; working paths, branches, issue numbers, and commit hashes stay out ([reader-facing identifiers](manuscript-review.md#reader-facing-identifiers)).
- **Software citation** (Smith, Katz, and Niemeyer 2016): cite software that shaped a result — including scripts, models, and notebooks — in the reference list with version and identifier. Cite the software itself, and its paper as well, never the paper in its place.
- **AI disclosure belongs to the authors:** whether and where AI use is disclosed follows the venue. Record what was drafted and leave the declaration for the authors to confirm.
- **Every reference is real** (Elsevier generative-AI policy): before submission, confirm each resolved record is the cited work and account for corrections or retractions affecting the claim. Disclose AI-made figures in their captions.

## Shared article requirements

- **Choosing the display** (Ehrenberg 1977; ACS Guide 4.1, 4.2): apply the [conditions table and result plot principle](#argument). Use a figure for trends, comparisons, or relationships seen at a glance; use a table with short, parallel cells and brief notes (one quantity, unit, and aggregation per column) for exact values a reader will compare or reuse; use an equation for mathematical relations. For phase equilibrium, use a ternary diagram with tie lines for a liquid split and a phase map with boundaries for a flash grid.
- **Read displays in both directions** (ACS Guide 4.1.2, 4.2.3): cite displays in order of first mention, with a sentence interpreting each display and each decision-bearing panel or row.
- **Scientific provenance:** present data source, equations, parameter values, units, assumptions, comparison basis, and uncertainty. Trace data to their origin and include comparison with published values as part of the evidence (Bazyleva et al. 2021; Cummings et al. 2009).
- **Result-led captions:** a figure caption states the quantity, conditions, comparison, and supported observation; a table caption states what the values compare; a caption formula applies to every row or states its exceptions. For standalone clarity (ACS Guide 4.1.3, 4.1.4), define every symbol, line, and marker and state what any error bar or band represents. Where the venue prefers descriptive captions, the caption states what is shown and the text states the finding. Place figure captions below figures and table captions above tables.
- Follow the [scientific table rules](../visualize/latex-layout-and-qa.md#scientific-tables).

## Structure

Use the applicable subset in order:

1. title following the [Rule of One](#argument), omitting novelty adjectives and putting emphasis in the first phrase (ACS Guide 2.3.2), then authors, affiliations, and date;
2. informative abstract stating question and gap, method, principal result with conditions, and supported implication, within venue length and without citations;
3. keywords, and a nomenclature list when the venue uses one ([notation](#equations-quantities-and-units));
4. introduction as **Create a Research Space** (Swales 1990): territory, gap, contribution, with literature review establishing the gap and comparison baseline;
5. formulation, theory, or governing equations;
6. experimental, computational, or analytical methods;
7. verification, validation, and uncertainty when they support the claims;
8. results;
9. discussion;
10. conclusions;
11. statements required by the [venue package](manuscript-review.md#manuscript-structure-review) (data, code, funding, conflicts);
12. references in venue style, and selected appendices.

This is **IMRaD as four questions** (Gastel and Day 2022; Sollaci and Pereira 2004): why, how, what, and so what, with engineering variants (model section, combined Results and discussion, or alternating methods and results). Discussion interprets and bounds; conclusions state what was learned (ACS Guide 2.3.8), pairing each finding with its consequence or domain of validity. Use conventional top-level headings; subheadings name the system, study, or step, never an internal label. Merge adjacent sections when the argument is clearer without a split.

### Journal template currency rule

Verify the target journal's live official author instructions and current `.cls`/`.sty` files at submission time rather than guessing or relying on cached or stale templates. Record the guide URL, template version, and access date in `docs/scientific/writing/STYLE.md`. Keep publisher class files untouched and check whether arXiv or journal upload requires compiled `.bbl` files or a specific TeX engine.

## Skeletons by paper type

Start from the skeleton shared by published papers of the same type and venue:

- **Thermodynamic model:** model section named for the theory, split by physics, then results in rising system complexity (pure, binary, ternary).
- **Process, techno-economic, or optimization:** [problem statement](#methods-reproducibility) in standard form, unit and cost models, then results by study, with cost basis, boundary before the metric, and sensitivity versus uncertainty.
- **Rate-based column:** **validate, then use** — validation against plant or pilot data precedes sensitivity, design, or case studies.
- **Software** (JOSS review criteria): need and gap against existing packages, design trade-offs, verification against an independent reference, measured performance, limitations, and availability. User documentation stays in the documentation.
- **Multi-paper dissertation:** one argument with an integrating introduction and conclusion and co-author contributions stated per chapter. Each paper's abstract owns its results; a preface gives what the reader needs first; a bridge states what the next paper uses; the dissertation's answer carries decisive evidence; the synthesis states what changes when papers are read together. A claimed handoff names what passed between papers, its version, and what else changed; label conceptual links and future tests as such.

## Supplement

The supplement keeps the main text readable. Cite its derivations, term-by-term expansions, extra cases, full tables, data, and notebooks from the main text. Keep the problem statement, new model relations, and validation summaries for main claims in the main text. Archive reusable data separately as machine-readable files because PDF supplements hinder reuse and receive less scrutiny (ACS Guide 3.1.4). When a supplement has outgrown its use, plan the cuts with the [supplement page-budget audit](manuscript-review.md#supplement-page-budget-audit).

## Evidence guard

Every summarized or revised claim keeps its evidence's subject, population and subset, condition, evidential role (fitted, withheld, or independent), comparator, statistic, and boundary. Preserve numbers and uncertainty when revising or condensing a promoted result. State limitations as physical findings or bounds on the tested domain.

Test quantifiers and certainty verbs against the least supportive case. Name a case or set for its actual membership and define what range endpoints represent. A comparison changes one thing or states what else changed. Compare costs for the same product and accounts under the [stated cost basis](#methods-reproducibility). List every input a plain-language deliverable needs for its equation.

## Scientific prose

Write direct, active, specific prose that preserves scientific meaning, uncertainty, provenance, and limitations. Practice **calibrated hedging** (Hyland 1996; IEEE Author Center): state a supported finding plainly with its conditions and uncertainty, and hedge only what the evidence leaves open. Over-qualifying misreports the evidence as surely as inflating it.

Write for **a reader outside the project** (Mensh and Kording 2017, Rule 2): define terms, abbreviations, and metrics at first use, treating the abstract as standalone text, and keep one meaning per technical term throughout. Use scientific descriptions in prose, captions, table cells, legends, axis labels, and slides. Internal run/fit codes, issue or pull-request numbers, commit hashes, and repository paths require [reader-facing inspection](manuscript-review.md#reader-facing-identifiers). Keep agent actions, repository operations, build commentary, and chronological work history out of rendered scientific prose.

Judge sentence links by **reader expectations** (Gopen and Swan 1990): old information opens a sentence and new, emphasized information closes it.

Watch for these prose defects:

- formulaic openers, canned transitions, repeated connective scaffolding, false binary contrasts, dramatic fragments, rhetorical setups, and padded repeated structures;
- unsourced vague attribution, unsupported significance or novelty, empty participial tails, vague declarations, business language, chatbot residue, meta-commentary, and internal repository or workflow language;
- synonym cycling or terminology drift for one scientific referent;
- wording or citation scope that fails [Revision fidelity](#revision-fidelity) or the [evidence guard](#evidence-guard);
- over-editing that invents first person, stakes, mechanisms, contrarian framing, or staccato prose; and
- departures from [fitness for purpose](numerical-testing.md#fitness-for-purpose) or [emphasis in proportion](#emphasis-in-proportion).

Preserve evidence-calibrated hedging, passive voice when the actor is irrelevant, field-appropriate first-person plural, exact technical terms, definitions, equations, symbols, methods, metrics, citations, source titles, genuine domain terms, and occasional semicolons, long sentences, or three-item lists carrying real logic. Author voice comes from supplied prior writing; venue calibration requires supplied requirements or inspected examples.

### Revision fidelity

Preserve supported content without inventing specifics or evidence, applying the [evidence guard](#evidence-guard) to every revised claim. Preserve signs, percentages, ranges, counts, units, equations, citations, citation scope, labels, cross-references, quotations, code, URLs, paths, figure and table identity, and technical terminology. Keep each value tied to its variable and denominator. Preserve effect direction and magnitude, negation, modality, aggregation, causality, limitations, exceptions, and whether an author or reviewer action is proposed, planned, completed, declined, or unresolved.

**Fidelity preserves truth, not boilerplate:** what must survive a revision is the scientific truth, its bounds, and its attribution, not every sentence that repeats them. State a qualifier once, where the term is defined or the scope is set, and let later claims inherit it. Merging verbatim echoes in the abstract, body, captions, and Conclusions is faithful when the bound still governs each claim that needs it; keep a local restatement only where the claim, read in place, would otherwise be false. Without this limit, every review round adds a qualifier and none can remove one, and the paper drifts toward an audit log ([subtraction and emphasis pass](manuscript-review.md#subtraction-and-emphasis-pass)).

- Match verbs to the evidence: write “considered during model selection” when alternatives were screened without presenting their comparison, and reserve “retained for comparison” for comparisons actually shown.
- Remove temporal revision language such as “now” unless the manuscript explicitly compares defined versions.
- Replace repository-ownership terms such as “owner,” “campaign,” and “retained result table” with the actual equation, calculation, validation study, or reported table meant for a reader.

## Revision responses and cover letters

### Peer-review rebuttal and response to referees

A response to referees follows **answer, then show** (Noble 2017) and treats peer review as a structured scientific audit rather than a prose exercise:

1. **Decompose every referee report into an atomic comment table.** Split compound paragraphs into numbered items (e.g., `R1.1`, `R1.2`, `R2.1`) and classify each item before editing:

| ID | Category | Action required | Target location | Disposition |
|---|---|---|---|---|
| `R1.1` | New computation | Re-run flash grid with updated binary parameters | Section 3.2, Table 2 | Completed |
| `R1.2` | Clarity | State mass vs. molar basis in caption | Figure 4 caption | Completed |
| `R2.1` | Scope dispute | Keep isothermal scope; cite adiabatic bound | Section 2.1, p. 4 | Declined with evidence |

2. **Complete all new runs and manuscript edits before drafting replies.** Never write a rebuttal reply that promises an unfinished calculation or cites a preliminary number. Reconcile every revised figure, table, and equation against retained outputs first, then apply [Fixing a review finding](#fixing-a-review-finding) so each requested addition lands in one home (main text or supplement) without duplicating claims.
3. **Answer directly in sentence 1 and give an exact location pointer.** Quote each atomic comment verbatim. Open the response with a one-sentence direct answer (`We agree and updated ...` or `We kept ... because ...`), summarize the scientific evidence, give the exact manuscript locator (section, page, line, figure, or table), and quote the revised wording when concise.
4. **Disagree respectfully with evidence.** When declining a requested change or additional calculation, state the physical, mathematical, or scope reason clearly, cite supporting numbers or published literature, and clarify the manuscript text at the point that prompted the question so future readers do not hit the same ambiguity.
5. **Verify the diff with `latexdiff`.** Generate and compile a tracked-changes PDF against the submitted revision (`latexdiff submitted.tex revised.tex > diff.tex`) and confirm that every change promised in the response letter appears in the rendered diff with matching numbers, notation, and labels.

### Cover letters

A cover letter gives the editor a short summary, not a copy of the abstract: why this journal, what is new, and what the editor needs to route the paper (ACS Guide 2.4.4). For a resubmission, open with the manuscript ID and a concise summary of the principal revisions.

## Sources

Principles across the PSE writing and scientific-method references cite these works:

- AACE International. *Cost Estimate Classification System — As Applied in Engineering, Procurement, and Construction for the Process Industries.* Recommended Practice 18R-97, 2020.
- American Chemical Society. *ACS Guide to Scholarly Communication.* doi:10.1021/acsguide
- Anderson, T. F.; Abrams, D. S.; Grens, E. A. Evaluation of parameters for nonlinear thermodynamic models. *AIChE J.* 1978, 24, 20. doi:10.1002/aic.690240103
- Andrews, M. J. Guidelines for use of commercial software and diagnostics in articles for JFE. *J. Fluids Eng.* 2011, 133, 010201.
- ASME. *Standard for Verification and Validation in Computational Fluid Dynamics and Heat Transfer.* ASME V&V 20-2009.
- Barker, M. et al. Introducing the FAIR principles for research software (FAIR4RS). *Sci. Data* 2022, 9, 622. doi:10.1038/s41597-022-01710-x
- Bazyleva, A. et al. Good reporting practice for thermophysical and thermochemical property measurements (IUPAC Technical Report). *Pure Appl. Chem.* 2021. doi:10.1515/pac-2020-0403
- Biegler, L. T. *Nonlinear Programming: Concepts, Algorithms, and Applications to Chemical Processes.* SIAM, 2010.
- BIPM. *The International System of Units (SI Brochure)*, 9th ed., 2019.
- Buckheit, J. B.; Donoho, D. L. WaveLab and reproducible research. In *Wavelets and Statistics*, Springer, 1995. doi:10.1007/978-1-4612-2544-7_5
- Celik, I. B. et al. Procedure for estimation and reporting of uncertainty due to discretization in CFD applications. *J. Fluids Eng.* 2008, 130, 078001.
- Cohen, E. R. et al. *Quantities, Units and Symbols in Physical Chemistry* (IUPAC Green Book), 3rd ed., 2007.
- Crameri, F.; Shephard, G. E.; Heron, P. J. The misuse of colour in science communication. *Nat. Commun.* 2020, 11, 5444. doi:10.1038/s41467-020-19160-7
- Cummings, P. T. et al. Joint statement of editors of journals publishing thermophysical property data. *Fluid Phase Equilib.* 2009, 276, 165.
- Ehrenberg, A. S. C. Rudiments of numeracy. *J. R. Stat. Soc. A* 1977, 140, 277.
- Elsevier. Generative AI policies for journals, as stated in its guides for authors.
- Eurachem. Magnusson, B.; Örnemark, U., Eds. *The Fitness for Purpose of Analytical Methods*, 2nd ed., 2014.
- Gastel, B.; Day, R. A. *How to Write and Publish a Scientific Paper*, 9th ed. Cambridge University Press, 2022.
- Goodman, S. N.; Fanelli, D.; Ioannidis, J. P. A. What does research reproducibility mean? *Sci. Transl. Med.* 2016, 8, 341ps12. doi:10.1126/scitranslmed.aaf5027
- Gopen, G. D.; Swan, J. A. The science of scientific writing. *Am. Sci.* 1990, 78, 550.
- Halmos, P. R. How to write mathematics. *Enseign. Math.* 1970, 16, 123.
- Hyland, K. Writing without conviction? Hedging in science research articles. *Appl. Linguist.* 1996, 17, 433. doi:10.1093/applin/17.4.433
- IAASB. *International Standard on Auditing 320: Materiality in Planning and Performing an Audit.*
- IEEE Author Center. Structure your article.
- JCGM 100:2008. *Evaluation of Measurement Data: Guide to the Expression of Uncertainty in Measurement* (GUM). doi:10.59161/JCGM100-2008E
- Journal of Fluids Engineering. Editorial policy statement on the control of numerical accuracy (1986; revised 1993).
- Journal of Open Source Software. Review criteria.
- Knuth, D. E.; Larrabee, T.; Roberts, P. M. *Mathematical Writing.* MAA Notes 14, 1989.
- Kontogeorgis, G. M. et al. Industrial requirements for thermodynamic and transport properties: 2020. *Ind. Eng. Chem. Res.* 2021, 60, 4987. doi:10.1021/acs.iecr.0c05356
- Mathias, P. M. Guidelines for the analysis of vapor–liquid equilibrium data. *J. Chem. Eng. Data* 2017, 62, 2231. doi:10.1021/acs.jced.7b00582
- Mensh, B.; Kording, K. Ten simple rules for structuring papers. *PLoS Comput. Biol.* 2017, 13, e1005619. doi:10.1371/journal.pcbi.1005619
- Mermin, N. D. What's wrong with these equations? *Phys. Today* 1989, 42(10), 9.
- National Academies of Sciences, Engineering, and Medicine. *Reproducibility and Replicability in Science.* 2019. doi:10.17226/25303
- NETL. *Cost Estimation Methodology for NETL Assessments of Power Plant Performance* (QGESS), NETL-PUB-22580, 2021; updated as DOE-NETL-2024/4856, 2025.
- Noble, W. S. Ten simple rules for writing a response to reviewers. *PLoS Comput. Biol.* 2017, 13, e1005730. doi:10.1371/journal.pcbi.1005730
- Oberkampf, W. L.; Trucano, T. G. *Verification and Validation in Computational Fluid Dynamics.* SAND2002-0529, 2002. doi:10.2172/793406
- Parkinson, C. N. *Parkinson's Law, and Other Studies in Administration.* Houghton Mifflin, 1957.
- Raue, A. et al. Structural and practical identifiability analysis of partially observed dynamical models by exploiting the profile likelihood. *Bioinformatics* 2009, 25, 1923. doi:10.1093/bioinformatics/btp358
- Rubin, E. S. et al. A proposed methodology for CO2 capture and storage cost estimates. *Int. J. Greenh. Gas Control* 2013, 17, 488. doi:10.1016/j.ijggc.2013.06.004
- Saltelli, A. et al. Why so many published sensitivity analyses are false. *Environ. Model. Softw.* 2019, 114, 29. doi:10.1016/j.envsoft.2019.01.012
- Smith, A. M.; Katz, D. S.; Niemeyer, K. E. Software citation principles. *PeerJ Comput. Sci.* 2016, 2, e86. doi:10.7717/peerj-cs.86
- Sollaci, L. B.; Pereira, M. G. The introduction, methods, results, and discussion (IMRAD) structure: a fifty-year survey. *J. Med. Libr. Assoc.* 2004, 92, 364.
- Swales, J. M. *Genre Analysis: English in Academic and Research Settings.* Cambridge University Press, 1990.
- Taylor, B. N.; Kuyatt, C. E. *Guidelines for Evaluating and Expressing the Uncertainty of NIST Measurement Results.* NIST TN 1297, 1994. doi:10.6028/NIST.TN.1297
- Thol, M. et al. EOS-LNG: a fundamental equation of state for the calculation of thermodynamic properties of liquefied natural gases. *J. Phys. Chem. Ref. Data* 2019, 48, 033102. doi:10.1063/1.5093800
- Thompson, A.; Taylor, B. N. *Guide for the Use of the International System of Units (SI).* NIST SP 811, 2008.
- TOP Guidelines (Transparency and Openness Promotion), Center for Open Science, 2025 update.
- Whitesides, G. M. Whitesides' group: writing a paper. *Adv. Mater.* 2004, 16, 1375. doi:10.1002/adma.200400767
- Wilkinson, M. D. et al. The FAIR guiding principles for scientific data management and stewardship. *Sci. Data* 2016, 3, 160018. doi:10.1038/sdata.2016.18
- Zimmermann, A. W. et al. Techno-economic assessment guidelines for CO2 utilization. *Front. Energy Res.* 2020, 8, 5. doi:10.3389/fenrg.2020.00005
