# Contributing

## The bar for a new number

Any number that appears in README.md or FINDINGS.md must be:

1. produced by a function in `src/vintagerisk/`, not by a notebook or a shell
   one-liner;
2. written to `results/` by `scripts/build_all.py`;
3. pinned by an assertion in `tests/test_findings.py` that fails if it drifts;
4. registered in `CLAIMS` in `scripts/check_claims.py` so the prose cannot go
   stale independently of the analysis.

Tables are not typed by hand. Wrap them in `<!-- table:name -->` markers, add a
generator to `scripts/generate_tables.py`, and let CI's `--check` run keep them
honest: a table has dozens of cells and registering each one as a claim is not
practical.

If you cannot do all four, the number does not go in the prose.

## Adding a data source

Sources are pinned by commit and hash. To add one:

1. Find the raw file and get the commit: `git ls-remote https://github.com/OWNER/REPO.git HEAD`
2. Download it once and hash it: `sha256sum FILE`
3. Add an `_add(...)` block to `src/vintagerisk/sources.py` with the repo,
   commit, path, hash, byte count, the **originating publisher** (not the mirror),
   and the license terms.
4. Regenerate NOTICE.
5. Add a parser to `ingest.py` and at least one validation check in `validate.py`
   that would fail if the parse silently broke.

Never commit upstream data. Never pin to a branch name.

## Adding a track

A track answers one falsifiable question. Its module docstring must state:

- the question, in a form that could come out either way;
- the data, including what was unreachable and what replaced it;
- the method, including the specific error the method exists to avoid;
- the caveat that would most change the conclusion.

If the original question could not be answered, say so at the top and explain why
the substitute is a different question. Do not quietly swap in a proxy.

## Things that have already gone wrong here

Read these before writing an estimator. Each one shipped and had to be caught:

- **Fitting a trend on the full sample and testing deviations from it.**
  Guarantees mean reversion by construction. Track 3 uses expanding windows;
  `test_expanding_trend_uses_no_future_information` enforces it.
- **Dividing by a residual sigma estimated on a short window.** Inflates early
  values and loads the extreme deciles with early observations. See
  `sigma_scaling_artifact()`.
- **Picking a diagnostic that confirms what you already believe.** The first test
  for the sigma-scaling problem gave 1.51 vs 1.49, which is no separation, but
  it cleared the threshold that had been chosen and looked like confirmation.
  Both the working diagnostic and the failed one are now pinned.
- **Treating correlated rows as independent.** Naive standard errors here
  understate uncertainty by 3 to 8x. Use `_block_bootstrap` and think about what
  the block should be; track 3 blocks on calendar month, tracks 4 and 5 on metro,
  for different reasons.
- **Assuming a monthly panel is contiguous.** It is not, including in large
  metros. Use `regular_panel()`.
- **Comparing two series that differ in more than one way.** Case-Shiller and
  Zillow differ in metro coverage *and* era. Match on both before concluding
  anything about measurement.

- **Running a fixed number of alternating projections.** Twelve passes absorb
  this panel's fixed effects; they do not absorb every panel's. A weakly
  connected one needs 194. Use `panelmath.demean_two_way`, which iterates to a
  tolerance and raises rather than returning half-absorbed data.
- **Absorbing fixed effects once and then bootstrapping.** That treats the
  estimated effects as known. Pass `unit_codes` and `time_labels` to
  `panelmath.block_bootstrap` so every draw re-absorbs.
- **Merging a twice-drawn bootstrap block into one unit.** A block drawn twice is
  two units; treating it as one shrinks the interval.
- **Optimising an estimator without an equivalence test.** Every function in
  `panelmath` is tested against the naive version it replaced. A fast estimator
  that is subtly different from the slow one is worse than no estimator.

- **Defining a unit's "own norm" with full-sample fixed effects.** That lets
  years after *t* decide what was normal at *t*. It inflated track 10's
  coefficient by 54%. Use expanding windows, as track 3 does.
- **Assuming a block is the same thing as a fixed-effect unit.** `block_bootstrap`
  now detects whether blocks nest inside units, because minting a new unit per
  draw when they do not absorbs effects nobody requested. The symptom was a point
  estimate landing outside its own confidence interval.
- **Trusting an upstream vintage to have the same shape as its siblings.** One
  QCEW year is the file concatenated with itself, header row and all. Coerce
  types, then filter, then assert an invariant (one row per unit per period).
- **Reading a strong R-squared as a strong finding.** Track 10's first version
  had R² 0.59 and was mostly look-ahead plus a denominator that did nothing.
  Always ask what the result looks like with the interesting variable removed.

- **Inner-joining a reference table without checking its coverage.** The Census
  population extract carries 275 of ~390 MSAs, so tracks 4 and 5 silently ran on
  209 metros and overstated the elasticity by 13%. It went unnoticed for four
  rounds and was found only when a per-metro brief came back with an empty
  section. Check coverage against the panel, not against the file.
- **Joining two sources that use different vintages of the same code system.**
  HUD's 2015 FMR file uses pre-2013 CBSA numbering; Census permits use current.
  Los Angeles failed to join and vanished from every wage-based result. Check the
  join against the largest members of the panel, where a gap is obvious.
- **Comparing two series across different windows.** The affordability peak
  looked like it moved sixteen years; it had not moved at all, and the annual
  ratio simply stopped two years before the monthly payment did.
- **Hardcoding a summary number into output that takes parameters.** The screen
  CLI printed a fixed "56 points" that was wrong for any non-default threshold.
- **Exporting a function whose name collides with a module.** `from .property
  import validate` at package level shadows `vintagerisk.validate`.

- **Testing what is present instead of what is missing.** Five join bugs here
  passed the full suite. Run `python -m vintagerisk.coverage` after touching
  any join, and add the frame to `coverage.audit()` if it is new.
- **Fixing a bug in one place when the same code exists in two.** The CBSA
  renumbering was fixed in `county_to_cbsa` and left broken in `fmr_metro`, which
  made the second instance harder to spot, not easier.

- **Assuming a panel's membership is fixed.** Zillow's metro coverage doubles
  across this sample, and because track 3 needs ten years of history before using
  an observation, late entrants appear only in later years. Composition and era
  are entangled by construction, and the 3-year momentum result turned out to be
  carried by it. Run `attack_panel_composition` against any new time-series
  finding.
- **Testing a confound with a restriction that removes two things at once.**
  Attack 1 restricted to 15 Case-Shiller metros to rule out a metro-set effect,
  but all 15 are early entrants, so the restriction removed late entrants and the
  era simultaneously. A balanced panel was needed to separate them.

- **Treating a null as the safe answer.** Track 5 reported no detectable effect;
  on a balanced panel the same coefficient excludes zero. A null is fragile to
  composition in exactly the way a positive result is, and needs the same checks.

- **Writing a tool that edits documents without a shrink guard.** The table
  generator once deleted three sections of FINDINGS.md, because an empty marker
  pair failed to match and the regex ran on to the next closing marker. It
  reported success. Any document-rewriting code needs balance checks, an
  idempotence test, and a refusal to shrink the file materially.

- **Rebinding a module global to change a default argument.** Python binds
  defaults at definition, so `expanding_trend_stretch(min_history=MIN_HISTORY)`
  ignores later reassignment. A specification curve reported exactly zero
  sensitivity to a setting it was never varying. Thread the parameter instead,
  and check that each lever moves the sample size (`influence(...)["inert"]`).
- **Building a specification curve only from choices you like.** That measures
  self-consistency. The grids here deliberately include the sigma-scaled measure
  documented elsewhere as contaminated, and half the curve disagrees as a result.
  Ruling that half out is legitimate only because independent evidence rules it
  out; ruling it out for disagreeing would not be.

- **Maintaining a constant "in parallel" with a shared config.** Track 6 kept its
  own carrying cost that happened to equal the `BuyRentAssumptions` default, so
  overrides were ignored by one of the two numbers it printed. Derive it, or the
  copies drift the moment anyone changes a setting.
- **Adding a parameter without adding a lever probe.** `tests/test_levers.py`
  asserts the probe set matches the dataclass fields exactly, so a new field with
  no probe fails the suite rather than going untested.

- **Mistaking robustness for predictive value.** A coefficient can survive every
  specification, a balanced panel, and an independent price series and still have
  no out-of-sample use, because all of those check consistency rather than
  prediction. Run `vintagerisk.holdout` against any new predictive claim.
- **Scoring a forecast against zero instead of the training mean.** Forward
  growth has a non-zero mean, so almost anything beats zero. The benchmark is
  what a forecaster without the signal would have used.
- **Reporting one R-squared for a model used to rank things.** Level skill and
  ordering skill come apart: track 10 beats the naive forecaster on levels in
  100% of splits and has a within-year R-squared of -0.67. Report both.

## Style

`ruff check src scripts tests` and `pytest` must pass. Comments should explain
why a choice was made, especially when the obvious alternative is wrong.
