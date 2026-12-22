# Objective 3 · Numerical regression checkpoint

Development only, owner accepted at 5b1e3e0. Application source 6d7cf75f62eb0c2a5e97b31077ad58b4ae6a6764,
launcher pin f11b898. Clean offline wheel SHA-256
`c8c20131881eefc9f1af1cf520e6aee26170a46e252bc64a0188af9d7343c431`.

## Using Studio

Import a numeric CSV with at least 20 records. Select Regression, a finite
numeric target and 1–64 distinct finite numeric features. Remove identifiers
and columns that reveal the target. Use independent observations. This
random split is unsuitable for time series or grouped observations.
GET /api/v1/studio/recipes?task=regression lists Ridge. The default catalog
remains classification. Existing job submission uses recipe ridge, alpha
0.0001–10000 (default 1), seed and ordered features. No new dependencies.

Revision 1 shuffles source indices once using Python Random(seed). The first
floor(n/5) rows are reserved for test, the next floor(n/5) for validation
and remaining rows for training. Each partition returns to source order.
Only training data fit StandardScaler and Ridge (SVD, intercept) and supply
the constant mean predictor. Validation residual = observed minus predicted.
MAE and RMSE use every validation row, in target units. R² uses the validation
mean as reference, can be negative and is null for constant validation targets
(omitted from SQL metrics). Test stays unscored.

Studio evaluation v1 discriminates by task. Regression verifies the saved
configuration, dataset and artifact identities, exact membership, observations,
residuals, metrics and mean baseline before serving evidence. Optional
row_index on job evaluation selects a zero-based validation input. The UI
shows one-based data rows. Comparison requires matching task, snapshot,
target, ordered features, seed and partition. Differences are B minus A.
Regression requires complete predictions for reconciliation. No metric-only
fallback for damaged regression evidence. Registry stores the pipeline as
model.pkl. Viewing results never executes that artifact. No Playground support.

## Evidence and self-review

Ignored local evidence in .cache/obj3. Initial six failures in red.txt.
alpha.txt reproduced oversized integer overflow. Range validation now
precedes float conversion. all.txt has 61 passing Studio/API checks.
compat.txt has 44 passing launcher, Lab and inference checks plus one
skipped pre-7.4 workspace fixture. FastAPI TestClient deprecation warning.
TypeScript and Vite passed, 116.22 kB gzip entry. See installed.txt,
general-ml-evidence, browser.txt, submit.txt and activation.txt.
Initial browser selectors for Task and SVG opacity were corrected to the
accessible combobox and figure points. No application change required.

Raw bundled Diabetes (scaled=False), all ten inputs, seed 42, 266/88/88.
Separate scikit-learn calculation verified predictions and metrics.

| Predictor | MAE | RMSE | R² |
|---|---:|---:|---:|
| Training mean |55.5885|67.6054|-0.01193|
| Ridge 1 |37.4659|47.3574|0.50345|
| Ridge 100 |37.0941|47.1826|0.50711|
| Browser submission 0.5 |37.5053|47.4159|0.50222|

Single validation split, no model superiority claim. Synthetic adverse
R² -23.297, constant validation undefined, invalid target row 5 refused.
Browser covered 1440 and 360 px, inspection, comparison, Registry and
Qwen selection. No new generation or live classification benchmark.
Verified locked backup, database integrity, schema 5, prior and new slot
rehearsals and owner snapshot equality. Shortcut reused verified listener.
Rollback by managed stop, restore previous launcher pin and reopen retained
361d97b after backup and rehearsal. Never overwrite newer owner records.

Self-review 7.70 → 8.65/10 across 100/100 weighted dimensions, partial
evidence in each. No independent assessment.

| Dimension | Initial → revised | Evidence and limitation |
|---|---|---|
|Functional|8 → 9|Fixed alpha overflow, verified installed form. Owner review pending.|
|Science|8 → 9|Added leakage and adverse controls. One real dataset.|
|Security|8 → 8|Verified row restriction and unchanged inference refusal. No new isolation assessment.|
|Reliability|8 → 9|Rehearsed rollback. No power-loss test.|
|Testing|7 → 9|Installed checks added. Historical workspace replay needs its fixture.|
|Architecture|8 → 8|Existing job path, separate evidence. Revisit recipe dispatch only when adding recipes.|
|Performance|7 → 8|Observed 4.235 and 4.922 seconds to completed poll. No peak memory or sustained load measurement.|
|Compatibility|8 → 9|Classifier tests, launcher and Lab selection. Older fixture unavailable.|
|UX|7 → 8|Scrollable exact tables, keyboard inspection and narrow checks. Human accessibility review pending.|
|Documentation|6 → 9|Protocol and evidence recorded here. Local harnesses are outside the package.|

## Owner acceptance · 2026-12-22

The owner trained Ridge on Wine to predict alcohol from 13 features,
inspected all 35 recorded validation predictions independently and
recalculated MAE, RMSE and R². All three matched the dashboard.
This is owner-reported manual verification of the recorded validation
results. It does not establish held-out test performance or Playground
inference eligibility. Objective 4 remains subject to plan review.
