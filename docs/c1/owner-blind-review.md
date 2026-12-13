# C1 blind relevance review

Review the six families below. All 24 listed sources are eligible for review.
For each question, record a grade for each local candidate and any relevant
source elsewhere in this packet. Use 0 for irrelevant, 1 for useful context
and 2 for direct evidence. Choose retrieval, ambiguity or insufficient evidence.
If more than one independent piece of evidence is needed, name each role and
list the source IDs that can fill it. A single source cannot fill both roles.
You can mark a question for discussion instead of guessing.

Enter your judgments here or in the separate JSON worksheet. Return whichever
format is easier. Example response format for an illustrative question:

`X-Q1 — retrieve. X-A=2, X-B=1, X-C=0. Roles: result [X-A], provenance [X-B].`

## H01

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H01-A | run | Warehouse B external-domain evaluation | Frozen on Warehouse A, evaluated on held-out Warehouse B without adaptation. F1 0.54. |
| H01-B | dataset | Warehouse B held-out inventory | Different barcode scanners and lighting from Warehouse A. Collected separately. |
| H01-C | run | Warehouse B adaptation | Updated weights using Warehouse B labels before measuring F1 0.72. |
| H01-D | run | Warehouse A random holdout | No records from Warehouse B. F1 0.81. |

Recorded relationship · H01-A evaluated on H01-B.

**H01-Q1** · Warehouse B external-domain evaluation frozen

Outcome ____ · Grades ____ · Required roles ____

**H01-Q2** · Can the original scanner model generalize to another facility without being refitted?

Outcome ____ · Grades ____ · Required roles ____

**H01-Q3** · Find the external score and the evidence that acquisition conditions differed.

Outcome ____ · Grades ____ · Required roles ____

**H01-Q4** · H01-A — which source describes the scanner and lighting change?

Outcome ____ · Grades ____ · Required roles ____

## H02

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H02-A | run | July forward validation | Trained on May and June. Scored only on July, after the training window. |
| H02-B | dataset | July demand snapshot | Source covers July 1–31. Rows are ordered by event date. |
| H02-C | run | July shuffled validation | Rows from May through July are spread across both fitting and validation sets. |
| H02-D | run | August forecast deployment | Produced predictions for August. Actual outcomes are not recorded. |

Recorded relationship · H02-A evaluated on H02-B.

**H02-Q1** · July forward validation May June

Outcome ____ · Grades ____ · Required roles ____

**H02-Q2** · Which experiment kept later observations out of fitting?

Outcome ____ · Grades ____ · Required roles ____

**H02-Q3** · Find both the out-of-time validation run and the snapshot dates.

Outcome ____ · Grades ____ · Required roles ____

**H02-Q4** · What was the measured accuracy of the August deployment?

Outcome ____ · Grades ____ · Required roles ____

## H03

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H03-A | run | Claims missingness audit | Compared null rates for each input field by outcome and found higher missingness on denied claims. |
| H03-B | dataset | Claims validation extract | Contains approval and denial outcomes. Uses explicit nulls for unavailable form inputs. |
| H03-C | run | Claims imputation sensitivity | Varied fill strategy and evaluated aggregate accuracy. No missingness breakdown by class. |
| H03-D | run | Claims outlier audit | Examined extreme payouts on complete cases only. |

Recorded relationship · H03-A evaluated on H03-B.

**H03-Q1** · claims missingness audit null denied

Outcome ____ · Grades ____ · Required roles ____

**H03-Q2** · Did absent measurements occur disproportionately for one class?

Outcome ____ · Grades ____ · Required roles ____

**H03-Q3** · Find the class-dependent null result and confirm how missing inputs are represented.

Outcome ____ · Grades ____ · Required roles ____

**H03-Q4** · H03-A — which extract defines the outcome labels and null encoding?

Outcome ____ · Grades ____ · Required roles ____

## H04

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H04-A | run | Pump anomaly alert comparison | Compared two detectors on labeled alerts. The validation set excludes synthetic failures. |
| H04-B | dataset | Pump field validation set | Contains confirmed failures and false alerts reviewed by technicians. |
| H04-C | run | Pump anomaly alert comparison | A synthetic anomaly experiment with injected failures and alerts. |
| H04-D | run | Pump detector CPU benchmark | Reports time per sensor batch only. |

Recorded relationship · H04-A evaluated on H04-B.

**H04-Q1** · pump anomaly alert comparison labeled technicians

Outcome ____ · Grades ____ · Required roles ____

**H04-Q2** · Which fit compares fault alarms against genuine breakdowns?

Outcome ____ · Grades ____ · Required roles ____

**H04-Q3** · Find the Pump anomaly alert comparison.

Outcome ____ · Grades ____ · Required roles ____

**H04-Q4** · H04-A — recover the dataset supplying externally reviewed labels.

Outcome ____ · Grades ____ · Required roles ____

## H05

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H05-A | run | Defect calibration reliability | A reliability plot compares confidence bins to observed defect frequencies. |
| H05-B | dataset | Defect validation snapshot | Production-line inspection labels from a separate validation period. |
| H05-C | run | Defect scoring threshold grid | Changes accept/reject cutoff and reports precision and recall. |
| H05-D | run | Defect confidence distribution | Histogram of model confidence alone, without outcome frequency. |

Recorded relationship · H05-A evaluated on H05-B.

**H05-Q1** · defect calibration reliability confidence bins

Outcome ____ · Grades ____ · Required roles ____

**H05-Q2** · Was the model overconfident compared to actual outcomes?

Outcome ____ · Grades ____ · Required roles ____

**H05-Q3** · Find the probability reliability result and the source of the inspection labels.

Outcome ____ · Grades ____ · Required roles ____

**H05-Q4** · Find the calibration intercept on the independent test snapshot.

Outcome ____ · Grades ____ · Required roles ____

## H06

| Source | Type | Title | Evidence |
| --- | --- | --- | --- |
| H06-A | run | Pump vibration feature omission | Retrained after removing the vibration channel. Validation AUC dropped by 0.06. |
| H06-B | run | Pump full-channel baseline | Reference fit for omission study. Uses vibration, torque and temperature. |
| H06-C | run | Pump permutation importance | Shuffles vibration values at scoring time. No retraining. |
| H06-D | dataset | Pump sensor schema | Documents units and channel names. Contains no evaluation scores. |

Recorded relationship · H06-A compared with H06-B.

**H06-Q1** · pump vibration feature omission AUC

Outcome ____ · Grades ____ · Required roles ____

**H06-Q2** · Which test left a sensor out and fitted the model again?

Outcome ____ · Grades ____ · Required roles ____

**H06-Q3** · Find the removal result and the original configuration it compared with.

Outcome ____ · Grades ____ · Required roles ____

**H06-Q4** · H06-A — which run establishes the complete predictor set?

Outcome ____ · Grades ____ · Required roles ____
