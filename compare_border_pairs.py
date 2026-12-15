"""Reproduce Table 2's preferred model and compare it to broader designs."""

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from replicate import MEMBER, VARIABLES, balanced_sample, read_panel

BORDER_MEMBER = "minwage_dubeRESTAT/QCEWindustry_minwage_contig.dta"
CONTROLS = [*VARIABLES, "lnemp_TOT"]
KEYS = ["county", "period", "state_fips"]
COUNTY_QUARTER = ["county", "period"]
PAIR_QUARTER = ["pair_id", "period"]
FIGURE_PATH = Path(__file__).resolve().parent / "figures" / "border-pair-estimates.png"
NORMAL_95 = 1.96


def fit(sample, fixed_effects, border_clusters=False, weights=None):
    coefficients, covariance, adjusted_covariance = fit_model(
        sample, CONTROLS[0], CONTROLS[1:], fixed_effects, border_clusters, weights
    )
    return coefficients[0], np.sqrt(covariance[0, 0]), np.sqrt(adjusted_covariance[0, 0])


def fit_model(sample, outcome_name, regressor_names, fixed_effects, border_clusters, weights=None):
    columns = [outcome_name, *regressor_names]
    groups = sample.groupby(fixed_effects)
    if weights is None:
        adjusted = sample[columns] - groups[columns].transform("mean")
    else:
        group_keys = [sample[key] for key in fixed_effects]
        weight_totals = weights.groupby(group_keys).transform("sum")
        weighted_sums = sample[columns].mul(weights, axis=0).groupby(group_keys).transform("sum")
        weighted_means = weighted_sums.div(weight_totals, axis=0)
        # Scaling both sides by sqrt(weight) yields WLS scores for the cluster covariance.
        adjusted = (sample[columns] - weighted_means).mul(np.sqrt(weights), axis=0)
    outcome = adjusted[outcome_name].to_numpy()
    regressors = adjusted[regressor_names].to_numpy()
    coefficients = np.linalg.lstsq(regressors, outcome, rcond=None)[0]
    residuals = outcome - regressors @ coefficients
    influence = (regressors @ np.linalg.inv(regressors.T @ regressors)) * residuals[:, None]
    scores = pd.DataFrame(influence, index=sample.index)
    residual_df = len(sample) - groups.ngroups - regressors.shape[1]

    def cluster_variance(keys):
        totals = scores.groupby([sample[key] for key in keys]).sum().to_numpy()
        clusters = len(totals)
        return totals.T @ totals, clusters

    state, state_count = cluster_variance(["state_fips"])
    variance = state.copy()
    cluster_adjusted_variance = state * state_count / (state_count - 1)
    if border_clusters:
        # Two-way clustering adds the two components and subtracts their overlap.
        segment, segment_count = cluster_variance(["border_segment"])
        joint, joint_count = cluster_variance(["state_fips", "border_segment"])
        variance += segment - joint
        cluster_adjusted_variance += segment * segment_count / (segment_count - 1)
        cluster_adjusted_variance -= joint * joint_count / (joint_count - 1)
    df_correction = (len(sample) - 1) / residual_df
    return coefficients, df_correction * variance, df_correction * cluster_adjusted_variance


def border_segments(pair_ids):
    county_ids = pair_ids.str.split("-", expand=True)
    states = county_ids.apply(lambda county_id: county_id.str[:2])
    return states.min(axis=1) + "-" + states.max(axis=1)


def inverse_pair_weights(sample):
    return 1.0 / sample.groupby(COUNTY_QUARTER)["pair_id"].transform("nunique")


def save_figure(labels, estimates, standard_errors):
    figure = Figure(figsize=(9.2, 4.2), facecolor="white", layout="constrained")
    axis = figure.subplots()
    rows = np.arange(len(labels))
    axis.axvline(0, color="#64748b", linestyle="--", linewidth=1, zorder=1)
    axis.grid(axis="x", color="#e2e8f0", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.plot(estimates, rows, color="#94a3b8", linewidth=1.1, zorder=2)
    for row, estimate, se in zip(rows, estimates, standard_errors):
        color = "#0f766e" if row >= rows[-2] else "#334e68"
        marker = "D" if row == rows[-1] else "o"
        axis.errorbar(
            estimate, row, xerr=NORMAL_95 * se, fmt=marker, color=color,
            elinewidth=1.9, capsize=4, markersize=7, zorder=3,
        )
        axis.text(1.02, row, f"{estimate:+.3f}", transform=axis.get_yaxis_transform(),
                  va="center", color=color, fontweight="bold")
    axis.set_yticks(rows, labels)
    axis.set_ylim(len(rows) - 0.5, -0.5)
    axis.set_xticks(np.arange(-0.4, 0.3, 0.1), ["−0.4", "−0.3", "−0.2", "−0.1", "0", "+0.1", "+0.2"])
    right_bound = max(0.24, estimates[-1] + NORMAL_95 * standard_errors[-1] + 0.02)
    axis.set_xlim(-0.41, right_bound)
    axis.tick_params(axis="both", length=0, pad=7, colors="#334155")
    axis.spines[["top", "right", "left", "bottom"]].set_visible(False)
    axis.set_xlabel("Restaurant employment elasticity", labelpad=10, color="#334155")
    axis.set_title("Minimum wage estimates by comparison design and weighting",
                   loc="left", fontsize=13, fontweight="bold", pad=12)
    FIGURE_PATH.parent.mkdir(exist_ok=True)
    figure.savefig(FIGURE_PATH, dpi=180)


def main():
    all_counties = read_panel(MEMBER, [*CONTROLS, *KEYS, "nonmissing_rest_both"])
    border_keys = [*KEYS, "pair_id"]
    border = read_panel(BORDER_MEMBER, [*CONTROLS, *border_keys, "nonmissing_rest_both"])
    national_sample = balanced_sample(all_counties, CONTROLS, KEYS)
    border_sample = balanced_sample(border, CONTROLS, border_keys)
    border_sample["border_segment"] = border_segments(border_sample["pair_id"])

    if border_sample.duplicated(["pair_id", "county", "period"]).any():
        raise ValueError("Unexpected duplicate county within a pair-quarter.")
    duplicates = border_sample.groupby(COUNTY_QUARTER)[CONTROLS].nunique()
    if duplicates.gt(1).any().any():
        raise ValueError("Repeated county-quarter rows disagree on regression inputs.")
    # San Francisco has different state codes in the two source files.
    border_county_quarters = border_sample[COUNTY_QUARTER].drop_duplicates()
    national_on_border = national_sample.merge(
        border_county_quarters, on=COUNTY_QUARTER, validate="one_to_one"
    )
    if len(national_on_border) != len(border_county_quarters):
        raise ValueError("Eligible border county-quarters are missing from the national sample.")

    stages = [
        ("1. All counties, quarter FE", national_sample, ["period"], False),
        ("2. Restrict all-county file to border keys", national_on_border, ["period"], False),
        ("3. Border pair rows, quarter FE", border_sample, ["period"], True),
        ("4. Border pair rows, pair-by-quarter FE", border_sample, PAIR_QUARTER, True),
    ]
    print("Design                                      Rows  Counties  Estimate     Delta        SE       95% CI")
    previous = None
    estimates = []
    standard_errors = []
    for label, sample, effects, two_way in stages:
        estimate, se, cluster_adjusted_se = fit(sample, effects, two_way)
        estimates.append(estimate)
        standard_errors.append(se)
        change = "—" if previous is None else f"{estimate - previous:+.6f}"
        print(f"{label:40} {len(sample):>7,}  {sample['county'].nunique():>8,}"
              f"  {estimate:+.6f}  {change:>9}  {se:.6f}"
              f"  [{estimate - NORMAL_95 * se:+.3f}, {estimate + NORMAL_95 * se:+.3f}]")
        previous = estimate
    print(f"Preferred model: {border_sample['pair_id'].nunique()} pairs, "
          f"{border_sample['state_fips'].nunique()} states, "
          f"{border_sample['border_segment'].nunique()} border segments.")
    print(f"Border rows before complete-case filtering: "
          f"{border['nonmissing_rest_both'].eq(66).sum():,}.")
    print("Published preferred coefficient and SE: +0.016, 0.098.")
    print(f"Preferred SE with additional cluster-count correction: {cluster_adjusted_se:.6f}")
    if (round(estimate, 3), round(se, 3)) != (0.016, 0.098):
        raise SystemExit("The rounded preferred result differs from Table 2.")
    weighted_estimate, weighted_se, _ = fit(
        border_sample, PAIR_QUARTER, border_clusters=True, weights=inverse_pair_weights(border_sample)
    )
    print(f"Preferred coefficient with inverse pair-count weights: {weighted_estimate:+.6f}"
          f" (SE {weighted_se:.6f}, 95% CI "
          f"[{weighted_estimate - NORMAL_95 * weighted_se:+.6f}, "
          f"{weighted_estimate + NORMAL_95 * weighted_se:+.6f}])")
    print(f"Change from the unweighted preferred estimate: {weighted_estimate - estimate:+.6f}")
    save_figure(
        ["All counties", "Restrict to border counties",
         "Count a county once per pair", "Within pair, unweighted",
         "Within pair, inverse pair weights"],
        [*estimates, weighted_estimate],
        [*standard_errors, weighted_se],
    )


if __name__ == "__main__":
    main()
