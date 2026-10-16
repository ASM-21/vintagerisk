"""Out-of-sample tests: would any of this have helped someone at the time?

Every result in this repo is fitted and evaluated on the same data. Three axes of
fragility are already measured, but all three ask "is the coefficient stable
across ways of computing it", and none asks the question a reader actually has:
if you had estimated the relationship using only what existed at some past date,
would it have predicted anything afterwards?

That is a strictly harder test and the only one that cannot be passed by
overfitting. A coefficient can be robust to every specification, survive a
balanced panel, replicate on an independent price series, and still have no
out-of-sample value, because all of those check consistency rather than
prediction.

METHOD. Split by calendar time, never randomly: rows are serially correlated and
a random split would let the model see its own future. Fit on observations whose
forward window closes on or before the cutoff, predict the observations that
start after it, and score with out-of-sample R-squared against the natural
benchmark.

WHICH BENCHMARK MATTERS. Against a zero-prediction baseline almost anything looks
good, because forward real growth has a non-zero mean. The honest benchmark is
the in-sample mean of the training period, which is what a forecaster without the
signal would have used. Both are reported, and the gap between them is usually
the whole story.

Out-of-sample R-squared can be negative. That is not a bug, and it is the most
informative outcome available here: it means the signal would have made a
forecaster worse than predicting the training average.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import panelmath as pm
from .tracks import t03_stretch_reversion as t03
from .tracks import t10_price_to_wage as t10


@dataclass
class Holdout:
    """One train/test split and what the fitted signal was worth on the test."""

    cutoff: int
    horizon: int
    n_train: int
    n_test: int
    beta_train: float
    beta_test: float
    r2_vs_train_mean: float
    r2_vs_zero: float
    r2_within_year: float
    sign_agrees: bool
    rank_correlation: float

    def as_dict(self) -> dict:
        return vars(self)


def _fit_predict(
    train: pd.DataFrame, test: pd.DataFrame, xcol: str, ycol: str
) -> tuple[float, float, float, float, float]:
    """Fit a slope on train, score it on test.

    The intercept is taken from the training data too. Using the test period's
    own mean would leak the very thing being predicted, and is an easy mistake to
    make when a helper "just centres" both sides.
    """
    x_tr, y_tr = train[xcol].to_numpy(float), train[ycol].to_numpy(float)
    beta = pm.simple_slope(x_tr, y_tr)
    intercept = y_tr.mean() - beta * x_tr.mean()

    x_te, y_te = test[xcol].to_numpy(float), test[ycol].to_numpy(float)
    predicted = intercept + beta * x_te

    ss_res = float(((y_te - predicted) ** 2).sum())
    ss_train_mean = float(((y_te - y_tr.mean()) ** 2).sum())
    ss_zero = float((y_te**2).sum())
    beta_test = pm.simple_slope(x_te, y_te)

    # Skill has two parts and they are worth separating, because a model can
    # score well on one while being actively misleading on the other. LEVEL skill
    # is getting the average right; CROSS-SECTIONAL skill is ordering metros
    # correctly within a year. Removing each test year's own mean from both the
    # prediction and the outcome strips the level component and leaves only the
    # ordering, which is the part anyone choosing between metros relies on.
    test_years = test["year"].to_numpy()
    resid_pred = predicted - pd.Series(predicted).groupby(test_years).transform("mean").to_numpy()
    resid_actual = y_te - pd.Series(y_te).groupby(test_years).transform("mean").to_numpy()
    ss_res_within = float(((resid_actual - resid_pred) ** 2).sum())
    ss_tot_within = float((resid_actual**2).sum())
    r2_within = 1.0 - ss_res_within / ss_tot_within if ss_tot_within else np.nan

    from scipy import stats as _stats

    rank = float(_stats.spearmanr(x_te, y_te).statistic) if len(x_te) > 10 else np.nan
    return (
        beta,
        beta_test,
        1.0 - ss_res / ss_train_mean if ss_train_mean else np.nan,
        1.0 - ss_res / ss_zero if ss_zero else np.nan,
        r2_within,
        rank,
    )


def holdout_curve(
    frame: pd.DataFrame, xcol: str, ycol: str, horizon: int, cutoffs
) -> list[Holdout]:
    """Expanding-window holdouts at each cutoff year.

    A row belongs to training only if its whole forward window closed by the
    cutoff. Including rows whose outcome extends past it would train the model on
    the period it is being asked to predict.
    """
    data = frame.dropna(subset=[xcol, ycol]).copy()
    results = []
    for cutoff in cutoffs:
        train = data[data["year"] + horizon <= cutoff]
        test = data[data["year"] > cutoff]
        if len(train) < 300 or len(test) < 300:
            continue
        beta, beta_test, r2_mean, r2_zero, r2_within, rank = _fit_predict(train, test, xcol, ycol)
        results.append(
            Holdout(
                cutoff=int(cutoff),
                horizon=horizon,
                n_train=len(train),
                n_test=len(test),
                beta_train=beta,
                beta_test=beta_test,
                r2_vs_train_mean=r2_mean,
                r2_vs_zero=r2_zero,
                r2_within_year=r2_within,
                sign_agrees=bool(np.sign(beta) == np.sign(beta_test)),
                rank_correlation=rank,
            )
        )
    return results


def track10_holdout(horizon: int = 5) -> dict:
    """The most robust finding in the repo, asked to predict."""
    frame = t10.price_to_wage_panel()
    frame = frame.assign(ptw_exp=t10.expanding_deviation(frame, "log_ptw"))
    results = holdout_curve(frame, "ptw_exp", f"fwd_{horizon}y", horizon, range(2008, 2015))
    return _summarise(results, "track 10: price-to-wage reversion, 5y")


def track3_holdout(horizon: int = 10) -> dict:
    """The other survivor, on the same test. It cannot take it.

    A training row needs its full forward window closed by the cutoff, and a test
    row needs a forward window that exists at all. With observations beginning in
    2009 and outcomes needing ten years, training requires a cutoff of at least
    2019 while testing requires start years of at most 2014. No cutoff satisfies
    both, so there is no valid split.

    This is reported rather than quietly skipped, and rather than relaxed by
    letting the windows overlap, which would train the model on the period it is
    asked to predict. The repo's most robust finding simply cannot be tested out
    of sample on fifteen years of usable observations.
    """
    obs = t03.build_observations()
    results = holdout_curve(obs, "stretch", f"fwd_{horizon}y", horizon, range(2013, 2022))
    out = _summarise(results, f"track 3: trend reversion, {horizon}y")
    if not results:
        usable = obs.dropna(subset=["stretch", f"fwd_{horizon}y"])
        out["why_untestable"] = (
            f"training needs year + {horizon} <= cutoff and testing needs "
            f"year > cutoff with an outcome; usable start years run "
            f"{int(usable['year'].min())}-{int(usable['year'].max())}, so no "
            "cutoff leaves enough on both sides"
        )
    return out


def _summarise(results: list[Holdout], label: str) -> dict:
    if not results:
        return {"finding": label, "n_splits": 0, "note": "no usable train/test split"}
    frame = pd.DataFrame([r.as_dict() for r in results])
    return {
        "finding": label,
        "n_splits": len(results),
        "median_r2_vs_train_mean": float(frame["r2_vs_train_mean"].median()),
        "worst_r2_vs_train_mean": float(frame["r2_vs_train_mean"].min()),
        "best_r2_vs_train_mean": float(frame["r2_vs_train_mean"].max()),
        "share_beating_train_mean": float((frame["r2_vs_train_mean"] > 0).mean()),
        "median_r2_within_year": float(frame["r2_within_year"].median()),
        "share_with_cross_sectional_skill": float((frame["r2_within_year"] > 0).mean()),
        "share_sign_agrees": float(frame["sign_agrees"].mean()),
        "median_rank_correlation": float(frame["rank_correlation"].median()),
        "splits": frame.to_dict(orient="records"),
    }


def within_year_decay(early=(2000, 2011), late=(2012, 2016), horizon: int = 5) -> dict:
    """Why the out-of-sample ordering fails, stated as a mechanism.

    The cross-sectional relationship does not invert between the training and
    test eras. It ATTENUATES: the within-year slope falls from about -0.18 to
    about -0.05, and the variance it explains from roughly 0.39 to 0.03. A model
    carrying the older, steeper slope then over-predicts the spread between
    metros, which is how a signal with the right sign scores worse than the year
    mean. Stating the mechanism matters because "the signal reversed" and "the
    signal weakened and was applied too strongly" call for different responses.
    """
    frame = t10.price_to_wage_panel()
    frame = frame.assign(ptw_exp=t10.expanding_deviation(frame, "log_ptw"))
    data = frame.dropna(subset=["ptw_exp", f"fwd_{horizon}y"])

    out = {}
    for label, (lo, hi) in {"early": early, "late": late}.items():
        sub = data[(data["year"] >= lo) & (data["year"] <= hi)]
        x = sub["ptw_exp"].to_numpy(float)
        y = sub[f"fwd_{horizon}y"].to_numpy(float)
        years = sub["year"].to_numpy()
        xc = x - pd.Series(x).groupby(years).transform("mean").to_numpy()
        yc = y - pd.Series(y).groupby(years).transform("mean").to_numpy()
        beta = float(xc @ yc / (xc @ xc)) if (xc @ xc) else np.nan
        r2 = 1.0 - float(((yc - beta * xc) ** 2).sum()) / float((yc**2).sum())
        out[label] = {"window": f"{lo}-{hi}", "within_year_beta": beta, "within_year_r2": r2, "n": len(sub)}

    out["attenuation_factor"] = (
        out["early"]["within_year_beta"] / out["late"]["within_year_beta"]
        if out["late"]["within_year_beta"]
        else np.nan
    )
    out["signal_inverted"] = bool(
        np.sign(out["early"]["within_year_beta"]) != np.sign(out["late"]["within_year_beta"])
    )
    return out


def run() -> dict:
    t10_result = track10_holdout()
    t3_result = track3_holdout()
    # The three-year horizon is testable where the ten-year one is not, so it is
    # reported as the closest available proxy, clearly labelled as a different
    # finding rather than a stand-in for the ten-year result.
    t3_short = track3_holdout(horizon=3)
    beats = [
        r
        for r in (t10_result, t3_result, t3_short)
        if r.get("share_beating_train_mean", 0) > 0.5
    ]
    return {
        "track10": t10_result,
        "track3_10y": t3_result,
        "track3_3y": t3_short,
        "within_year_decay": within_year_decay(),
        "n_findings_with_out_of_sample_value": len(beats),
        "n_findings_with_cross_sectional_skill": sum(
            1
            for r in (t10_result, t3_result, t3_short)
            if r.get("share_with_cross_sectional_skill", 0) > 0.5
        ),
        "interpretation": (
            "Out-of-sample R-squared is measured against the training-period mean, "
            "which is what a forecaster without the signal would have used. A "
            "negative value means the signal would have made them worse. Sign "
            "agreement and rank correlation are reported separately because a "
            "signal can order metros correctly while being useless for levels, "
            "and the reverse is also possible: `median_r2_within_year` strips "
            "each test year's mean from both sides and reports only the "
            "ordering skill that someone choosing between metros would rely on."
        ),
    }
