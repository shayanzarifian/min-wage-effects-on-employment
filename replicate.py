"""Reproduce Table 2, specification 1, restaurant employment (population control)."""

import shutil
import tempfile
from zipfile import ZipFile

import numpy as np
import pandas as pd
from fetch_data import ARCHIVE

MEMBER = "minwage_dubeRESTAT/QCEWindustry_minwage_all.dta"
VARIABLES = ["lnemp_rest_both", "lnMW", "lnpop"]


def read_panel(member, columns):
    # Read a seekable copy so pandas can skip unused parts of the Stata file.
    with ZipFile(ARCHIVE) as archive, archive.open(member) as source:
        with tempfile.TemporaryFile() as stata_file:
            shutil.copyfileobj(source, stata_file)
            stata_file.seek(0)
            return pd.read_stata(
                stata_file,
                columns=columns,
                convert_categoricals=False,
            )


def balanced_sample(panel, variables, keys):
    # The authors residualize by county before restricting to the balanced sample.
    values = panel[variables].astype("float64")
    county_residuals = values - values.groupby(panel["county"]).transform("mean")
    eligible = panel["nonmissing_rest_both"].eq(66)
    return panel.loc[eligible, keys].join(
        county_residuals.loc[eligible]
    ).dropna()


def main():
    keys = ["county", "period", "state_fips"]
    panel = read_panel(MEMBER, [*VARIABLES, *keys, "nonmissing_rest_both"])
    sample = balanced_sample(panel, VARIABLES, keys)
    adjusted = sample[VARIABLES] - sample.groupby("period")[VARIABLES].transform("mean")

    outcome = adjusted[VARIABLES[0]].to_numpy()
    regressors = adjusted[VARIABLES[1:]].to_numpy()
    coefficients, _, rank, _ = np.linalg.lstsq(regressors, outcome, rcond=None)
    residuals = outcome - regressors @ coefficients

    scores = pd.DataFrame(regressors * residuals[:, None], index=sample.index)
    state_scores = scores.groupby(sample["state_fips"]).sum().to_numpy()
    bread = np.linalg.inv(regressors.T @ regressors)
    covariance = bread @ (state_scores.T @ state_scores) @ bread
    n = len(sample)
    states = len(state_scores)
    periods = sample["period"].nunique()
    correction = (states / (states - 1)) * ((n - 1) / (n - periods - rank))
    standard_error = np.sqrt(covariance[0, 0])
    adjusted_standard_error = np.sqrt(correction) * standard_error

    print(f"County-quarters: {n:,}")
    print(f"Counties: {sample['county'].nunique():,}")
    print(f"Quarters: {periods}")
    print(f"State clusters: {states}")
    print(f"Minimum wage coefficient: {coefficients[0]:.6f} (published: -0.211)")
    print(f"State-clustered SE (CR0): {standard_error:.6f} (published: 0.095)")
    print(f"State-clustered SE (with finite-sample correction): {adjusted_standard_error:.6f}")

    if (n, round(coefficients[0], 3), round(standard_error, 3)) != (91080, -0.211, 0.095):
        raise SystemExit("The sample size or rounded estimate differs from Table 2.")


if __name__ == "__main__":
    main()
