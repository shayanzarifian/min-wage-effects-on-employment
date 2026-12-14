# Minimum wages and restaurant employment

How much does a minimum wage estimate change when neighboring counties become the comparison group? This independent Python replication uses the public archive for Dube, Lester, and Reich (2010) to reproduce restaurant employment estimates from Table 2 and trace how the coefficient changes across four comparison designs.

![Four comparison designs and one weighting check with 95% confidence intervals. The within-pair estimate is +0.016 unweighted and +0.017 with inverse pair-count weights.](figures/border-pair-estimates.png)

**The largest shift comes from comparing neighbors within each border pair.** With the same observations and weights, the elasticity moves from **−0.112 to +0.016**. Repeating counties that belong to multiple pairs moves it by only **+0.004**. The preferred estimate’s approximate 95% confidence interval spans zero, from **−0.176 to +0.209**.

## Reproduce from a fresh clone

Use Python 3.9–3.12. From the repository root, create an environment and run the analysis.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python fetch_data.py
python replicate.py
python compare_border_pairs.py
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1` and use `py -3` instead of `python3` if needed. Allow room for the 158 MB download and about 220 MB of temporary disk space for the data being read. The downloader verifies the archive’s SHA-256 checksum and reuses a verified copy on later runs. The two analysis scripts check their main results against the published values, and the comparison script regenerates the figure above.

## Published benchmarks

The estimates below regress log restaurant employment on log minimum wage. The coefficient is an elasticity. Figure steps 1, 3, and 4 reproduce published specifications. Step 2 adds the one-row-per-county-quarter estimate for the eligible border sample.

| Table 2 specification | Figure step | Published coefficient | Reproduced coefficient | Regression rows |
| --- | --- | ---: | ---: | ---: |
| (1) All counties, population control only | Separate benchmark | −0.211 | −0.210913 | 91,080 |
| (1) All counties, both controls | 1 | −0.176 | −0.176536 | 91,061 |
| (5) Stacked border pairs, common quarter effects, both controls | 3 | −0.112 | −0.111798 | 70,582 |
| (6) Stacked border pairs, pair-by-quarter effects, both controls | 4 | +0.016 | +0.016481 | 70,582 |

## How the estimate moves

All four stages control for log county population and log private-sector employment. The first row therefore uses a different control set from the population-only benchmark above.

| Comparison design | Rows | Elasticity | Change | Approx. 95% CI |
| --- | ---: | ---: | ---: | ---: |
| All-county file, quarter fixed effects | 91,061 | −0.1765 | — | [−0.364, +0.011] |
| Restrict that file to eligible border county-quarters | 33,245 | −0.1157 | +0.0609 | [−0.251, +0.020] |
| Count each county-quarter once per pair, quarter fixed effects | 70,582 | −0.1118 | +0.0039 | [−0.264, +0.041] |
| Compare neighbors within each pair and quarter | 70,582 | +0.0165 | +0.1283 | [−0.176, +0.209] |

The initial restriction matches eligible observations by county and quarter while keeping the national file’s county residuals. San Francisco appears in both files but has state code 06 in the national file and 99 in the border file, where the authors account for its city minimum wage. Matching on county and quarter retains all 66 San Francisco observations. Using one row per county-quarter from the border file gives the same coefficient as the matched national sample. The last stage holds the rows and weights fixed and replaces quarter fixed effects with pair-by-quarter fixed effects. A pair-quarter with one usable observation contributes no identifying variation to that stage. Changes are differences between point estimates calculated before rounding.

### What the weighting checks add

The paper already compares steps 3 and 4 on the same stacked border rows. We add step 2 and use it to quantify the effect of repeating county-quarters under common quarter effects. Counting each county-quarter once gives **−0.1157**. Counting it once per eligible pair gives **−0.1118**, a change of **+0.0039**. Switching to pair-by-quarter effects on the stacked rows moves the estimate by **+0.1283**, the largest shift in this sequence.

We also rerun the preferred pair-by-quarter model on the same 70,582 rows, keeping the controls and county demeaning fixed. A county-quarter that appears in `k` eligible pairs receives weight `1/k` in each, so its row weights sum to one before absorbing the pair-by-quarter effects. We use those weights both to absorb the fixed effects and to fit the regression. The elasticity moves from **+0.01648 to +0.01728**, a change of **+0.00080**. The preferred point estimate barely changes under this reweighting. Its approximate 95% interval widens slightly from **[−0.176, +0.209]** to **[−0.183, +0.217]**. Both intervals use two-way clustering by state and border segment and the same degrees-of-freedom adjustment.

These are descriptive sensitivity checks for the original sample and specifications. The plotted intervals describe uncertainty in each figure coefficient. Earlier work also addressed repeated counties by weighting observations inversely by their number of pair appearances. [Addison, Blackburn, and Cotti, section III](https://www.econstor.eu/bitstream/10419/68513/1/734400705.pdf#page=17)

<details>
<summary>Sample and inference details</summary>

- The scripts follow the authors’ `main analysis 11-6-09.do`: remove county means using the relevant archive file, apply the balance and complete-case restrictions, then absorb the time effects. The population-only all-county sample covers 1,380 counties and 66 quarters from 1990 Q1 to 2006 Q2. The preferred border model uses 504 counties and 754 pairs. The archive’s 70,620 eligible border rows fall to 70,582 when the private-sector control is required.
- The population-only benchmark reports the unadjusted state-clustered standard error. The comparison uses normal-approximation intervals, with state clustering for the first two stages and state and border-segment clustering for the last two. The variance calculation counts the absorbed time effects in its degrees-of-freedom adjustment.
- The exact historical Stata correction remains unverified. Additional cluster-count adjustments give standard errors of 0.095561 for the population-only benchmark and 0.099081 for the preferred border model. The controlled all-county coefficient rounds to −0.177 here and −0.176 in print.

</details>

## Data and citation

Dube, Arindrajit, T. William Lester, and Michael Reich (2010). “Minimum Wage Effects Across State Borders: Estimates Using Contiguous Counties.” *Review of Economics and Statistics*, 92(4), 945–964. [Paper](https://doi.org/10.1162/REST_a_00039) · [Harvard Dataverse replication archive, version 2](https://doi.org/10.7910/DVN/L4DUZ7)

The analysis reads the authors’ prepared national and border-pair Stata files directly from the ZIP. Git ignores the archive and all files under `data/raw/`. The code and rendered figure can be versioned independently of the raw data.
