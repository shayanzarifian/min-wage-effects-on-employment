"""Reproduce the restaurant-employment pre-trends in Table 3, specification (6)."""

from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

from compare_border_pairs import (
    BORDER_MEMBER,
    NORMAL_95,
    PAIR_QUARTER,
    border_segments,
    fit_model,
    inverse_pair_weights,
)
from replicate import read_panel

OUTCOME = "lnemp_rest_both"
REGRESSORS = ["lead_12", "lead_4", "lnMW", "lnpop"]
FIGURE_PATH = Path(__file__).resolve().parent / "figures" / "border-pair-pretrends.png"
# Stata lincom calls in PreTrends_nov_6_2009.do, in Table 3 order.
CONTRASTS = np.array([[1, 0, 0, 0], [1, 1, 0, 0], [0, 1, 0, 0]])
LABELS = ["12 quarters before", "4 quarters before", "Change from −12 to −4"]


def prepare_sample():
    keys = ["county", "countyreal", "pair_id", "pair_id_county", "period", "state_fips"]
    panel = read_panel(
        BORDER_MEMBER, [*keys, OUTCOME, "lnMW", "lnpop", "nonmissing_rest_both"]
    )
    # Match on exact quarter offsets within each county-pair panel before sample selection.
    panel_key = ["pair_id_county", "period"]
    panel = panel.dropna(subset=panel_key).copy()
    wage = panel.set_index(panel_key)["lnMW"]
    for lead in (12, 4):
        future = panel[panel_key].assign(period=panel["period"] + lead)
        panel[f"lead_{lead}"] = wage.reindex(future.set_index(panel_key).index).to_numpy()

    # The authors demean each variable within county on its available in-window rows.
    eligible = panel["nonmissing_rest_both"].eq(66) & panel["period"].between(25, 90)
    sample = panel.loc[eligible, [*keys, OUTCOME, *REGRESSORS]].copy()
    variables = [OUTCOME, *REGRESSORS]
    values = sample[variables].astype("float64")
    sample = sample.assign(**(values - values.groupby(sample["countyreal"]).transform("mean")))
    sample = sample.dropna(subset=variables).copy()
    sample["border_segment"] = border_segments(sample["pair_id"])
    return sample


def save_figure(results):
    figure = Figure(figsize=(8.5, 3.8), facecolor="white", layout="constrained")
    axis = figure.subplots()
    rows = np.arange(len(LABELS))
    for (label, estimates, errors), offset, color, marker in zip(
        results, (-0.13, 0.13), ("#334e68", "#0f766e"), ("o", "D")
    ):
        axis.errorbar(estimates, rows + offset, xerr=NORMAL_95 * errors,
                      fmt=marker, color=color, capsize=4, label=label)
    axis.axvline(0, color="#64748b", linestyle="--", linewidth=1, zorder=0)
    axis.grid(axis="x", color="#e2e8f0", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.set_yticks(rows, LABELS)
    axis.set_ylim(len(rows) - 0.5, -0.5)
    axis.tick_params(axis="both", length=0, pad=7, colors="#334155")
    axis.spines[["top", "right", "left", "bottom"]].set_visible(False)
    axis.set_xlabel("Restaurant employment elasticity (95% confidence intervals)")
    figure.suptitle("Pre-trends in the preferred border-pair model", fontweight="bold")
    axis.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False)
    FIGURE_PATH.parent.mkdir(exist_ok=True)
    figure.savefig(FIGURE_PATH, dpi=180)


def main():
    sample = prepare_sample()
    print(f"Regression rows: {len(sample):,}")
    results = []
    specifications = [("Unweighted", None), ("Inverse pair-count weights", inverse_pair_weights(sample))]
    for label, weights in specifications:
        coefficients, _, covariance = fit_model(
            sample, OUTCOME, REGRESSORS, PAIR_QUARTER, border_clusters=True, weights=weights
        )
        estimates = CONTRASTS @ coefficients
        errors = np.sqrt(np.diag(CONTRASTS @ covariance @ CONTRASTS.T))
        if weights is None:
            published = np.array([[0.009, 0.050, 0.041], [0.067, 0.172, 0.134]])
            actual = np.round([estimates, errors], 3)
            if len(sample) != 64_200 or not np.array_equal(actual, published):
                raise SystemExit("The rounded unweighted pre-trends do not reproduce Table 3.")
        results.append((label, estimates, errors))
        print(label)
        for contrast, estimate, error in zip(LABELS, estimates, errors):
            margin = NORMAL_95 * error
            print(f"  {contrast:26} {estimate:+.6f} (SE {error:.6f}, "
                  f"95% CI [{estimate - margin:+.6f}, {estimate + margin:+.6f}])")
    save_figure(results)


if __name__ == "__main__":
    main()
