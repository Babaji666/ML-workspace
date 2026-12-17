# Use the local dashboard

Start in the directory that contains your workspace. On Windows, run the following in PowerShell. Installation and the optional Wine example are covered in the [quick start](../README.md#quick-start-on-windows).

```powershell
.\.venv\Scripts\mlw.exe serve --workspace .ml-workspace --port 8000
```

Open [the dashboard on this computer](http://127.0.0.1:8000/). Keep the server running while using the browser. To reopen a different workspace, pass its directory to `--workspace`. If you choose another port, use that port in the browser and SDK. End users get the compiled interface, fonts and icons with the Python package.

If the browser shows `ERR_CONNECTION_REFUSED`, start the server again in PowerShell, wait for the startup message, and reload the page. The `frontend/index.html` file is source for the build. Use the local HTTP address so FastAPI can serve the built dashboard and its data.

## Navigate the dashboard

Use **Search workspace** or **Ctrl+K** (**Cmd+K** on Mac) to find a run, dataset, experiment or page. Arrow keys move through results, Enter opens the selection, and Escape closes search. Exact page names appear before workspace records. Case and repeated spaces do not affect page matches. The sidebar scrolls independently, and **Selected run** opens a disclosure below the primary destinations. The sidebar can collapse to icons on desktop. The sun or moon button switches theme. The browser remembers theme and sidebar width on this device. Scientific charts and the lineage map open from the relevant record. [Chart and lineage walkthrough](scientific-charts.md)

## Find the experiment that produced a model

1. Open **Run explorer** and search by experiment, dataset, logged model name or part of a run ID. Combine the search with a status filter or switch between newest and oldest first. **Experiments** groups attempts by experiment name. **Datasets** lists immutable snapshots and the number of runs linked to each.
2. Open a run. **Overview** shows its recorded scores, evaluation evidence, snapshot fingerprint and split sizes. **Configuration** shows the algorithm, feature list, preprocessing, estimator settings, seed and environment when the training manifest contains them.
3. Use **Lineage** to trace the input snapshot, output files, parent and subsequent reruns. Use **Artifacts** to preview a small text file or download a verified copy. Text previews are limited to 256 KiB. A saved model is available as a file. The dashboard never loads it into Python.
4. Follow **Next step** when evidence is missing or a run needs attention. **Recorded evidence** summarizes the recorded run state, evaluation evidence and any verified reproduction result. A completed fit or high validation score alone cannot establish deployment readiness or detect drift.

A tracking-only run can have a score without an algorithm, split or fitted model. You can still browse everything that was recorded. The detail page explains which evidence is missing.

### Run identity and evidence

The generated label combines the stored UTC start time to the second and the first eight characters of the run ID. Both inputs are fixed at creation. Changing the experiment's display name would leave the label intact. Two labels can coincide. Use **Copy run ID** in the detail view for the unique identifier. Explorer search and Ctrl+K accept the label or full ID. Opening a parent link always uses its full ID.

**Original** identifies an independent run. **Rerun of** links to its immediate parent. A completed rerun shows **Differs** when a recorded score difference exceeds the saved absolute tolerance. Expand **Verification details** to see the tolerance, last successful check or reason an outcome is unavailable. After a restart, open the child and use **Verify evidence** for a fresh check. Dates use local time. Hover over a date or focus it with Tab to see the UTC offset, zone and original timestamp with stored fractional precision. Press Enter or tap the date to keep that information open.

Use **Metric columns** to choose up to three recorded keys or clear every column. **Reset columns** restores the workspace default. Choices belong to this browser and workspace. A dash means the run did not record that key. Arbitrary scalar values retain their recorded scale. Use Compare to check whether two evaluations support a difference.

After a server restart, an unchecked completed rerun shows **Not checked**, with **Verification pending this session** under **Verification details**. The explorer makes one separate detail request for the latest completed run, so that card can verify the latest run as it loads. Individual table rows use metadata. The only automatic CSV profile is for the latest snapshot if it is at most 1 MiB.

## Compare two runs fairly

Select two runs in the explorer and open **Compare**, or open **Compare runs** and pick each side there. Use **Swap runs** to change the direction. The displayed difference is B minus A. For example, a change in accuracy from 90% to 92% is **+2 percentage points**. A change in macro-F1 from 0.90 to 0.92 is **+0.02**.

The service checks completion, dataset bytes, target, ordered split rows and evaluation definitions. When a pair fails these checks, the browser shows the reason, leaves the individual scores visible when available, and omits the difference. A green comparison describes an observed difference under the recorded evaluation conditions. Changing several training settings at once limits what you can conclude about its cause. [Comparison contract](comparison-and-rerun.md)

## Inspect data quality

Use **Import CSV** to save a named snapshot, then open **Inspect dataset**. Review row and column counts, missing cells, inferred types and the finite range for numeric columns. Filter the column table to **Needs review**, **With blanks**, **With NaN or infinity** or **Constant values**. From the snapshot you can download the saved bytes or find the runs that used them.

Empty and whitespace-only cells count as missing. A column is constant when every observed nonblank value has the same text. An entirely blank column is counted separately. Numeric NaN and infinity count as non-finite even in a mixed text column. The finite range excludes them. These checks identify columns worth investigating. Whether a value is valid for a particular experiment depends on the dataset and task.

The explorer automatically checks the latest snapshot up to 1 MiB. Larger snapshots can be scanned on request. Opening a dataset detail runs a full profile of that version. The import limit is 100 MiB per file. **Check storage integrity** shows the verified count and lists missing, damaged, unreferenced and temporary files. **Needs attention** means the findings are safe to leave. **Integrity fault** identifies referenced files requiring recovery. **Check could not finish** means the inventory is incomplete. See the [recovery steps](operations.md#reading-a-storage-check).

## Inspect training logs

Open **Logs** on a run to see saved messages in chronological order. The overview of a failed run also links directly to the failure. Refresh or page through long histories. The API preserves these records after the trainer exits. [Run log guide](run-logs.md)

## Repeat a supported run

Open the Wine logistic regression or decision tree and choose **Rerun locally**. Keep the page open while the installed Python environment checks the recipe and fits a new model on the same training rows. A successful request opens the new run. Its lineage points back to the original, and its evidence panel reports whether both validation scores match within an absolute tolerance of `1e-9`. A different score is a recorded outcome.

One browser-triggered fit can run at a time. If the environment differs, use the CLI command shown on the run with the matching environment. If the browser loses the result, open the original run at the same dashboard address and choose **Recover rerun**. It retrieves the same attempt, including after reload. If the browser has cleared its saved attempt, check the parent's **Lineage** before starting another fit. A run that stays **Running** links to instructions for confirming the trainer stopped and inspecting its saved logs. [Rerun prerequisites](comparison-and-rerun.md#read-a-rerun)

## Get an answer from the saved evidence

**Help center** explains common workflows. **Workspace Q&A** interprets supported questions locally. Open it from a run, dataset or comparison to carry that context into the answer. Try “Which dataset trained this model?”, “Which columns need attention?” or “Can I compare these two runs?”. The answer includes the relevant counts, fingerprint or compatibility reason and a link back to the record. An unsupported question brings up the available topics. This feature uses rules and recorded evidence and works offline.

## Recovering a view and navigating by keyboard

If the dashboard loses contact with the local API, check that `mlw serve` is running at the address open in your browser. Use **Try again** beside the error to reload the affected view. The run explorer refreshes its summary and evidence together. Dataset library and profile retries repeat the read in place. For a missing dataset version, **Dataset library** takes you back to the saved snapshots.

Tab and Shift+Tab cycle inside the open mobile menu or workspace search. Escape returns focus to the launcher. When a column profile is wider than the screen, tab from **Filter columns** to the table and use the left and right arrow keys to see the remaining columns.

## Inspect validation predictions (unreleased Stage 7.2)

Open a completed Wine run and select **Predictions**. Read the confusion matrix across each actual class to see where its examples were assigned. Select a cell, filter by **Prediction outcome**, or combine both controls. The per-class metrics always cover all validation rows. Support counts observed examples. An undefined ratio appears as **Undefined**.

Choose **Inspect** on a row to see its recorded probabilities, snapshot feature values, and copyable evidence reference. Snapshot indices start at zero after the CSV header. Filtering and pagination keep those indices stable. The two Wine recipes reserve all 36 held-out rows. Historical runs created with rc6 show a missing-evidence message. Inspecting a row reads the saved evaluation and leaves the run untouched.

## Inspect model disagreements (unreleased Stage 7.3)

In **Compare runs**, choose two compatible runs and expand **Prediction disagreements**. The initial list contains different predicted labels. Filter by correctness to distinguish rows only one model classified correctly from rows where both chose a wrong class. Two wrong predictions can differ. The summary always describes the whole validation partition.

Choose **Inspect row** to see the recorded probability for each class on each side, the shared feature values and both evidence references. Expand the exact values to copy either citation. A probability of 1 is a recorded model output. These observations describe this validation set and do not establish calibration, causation, statistical significance or general superiority. Swapping runs reverses the baseline and candidate. Historical aggregate comparisons remain available when prediction files are absent.


### Navigate and inspect prediction evidence

The confusion matrix uses actual classes down the rows and predicted classes across the columns. A check marks a correct count and a cross marks an incorrect count. Tab enters or leaves the matrix. Arrow keys move one cell at a time. Home and End move across the current row. Ctrl+Home and Ctrl+End go to the first and last cells. Enter or Space applies the focused cell as a filter.

Compare runs shows whole-validation correctness counts above the filters and matching-row counts above the results. Inspecting a row highlights its result. The probability bars share a 0–100% scale and display recorded model outputs. Expand **Exact probabilities** to read or copy the recorded numeric values, and **Evidence references** to read the full citations. The copy actions return the full references. Expand **Run identity** on a single run for the full ID and exact timestamp.

## Compute a local prediction (unreleased Stage 7.4c)

Open a qualified run and select **Playground**. Choose a recorded validation sample or enter features manually. The form lists the min and max observed in the fitted training rows. A range warning only describes where your value falls relative to those observations.

Select **Predict** to compute the class and probabilities locally. The result includes exact probabilities and a copyable computation receipt. A sample's **Recorded validation prediction** has its own row reference. Editing a feature clears the active computation. **Reset to sample** restores the source values for another explicit submission.

Historical trees without numerical exports and unqualified logistic runs have distinct availability messages. Use the recorded **Predictions** tab for historical evaluation evidence. Logistic training, evaluation and supported reruns remain available.

## Browse saved artifacts and find model inputs (unreleased Stage 7.4e)

Open the run's **Artifacts** tab to see the registered file count and the current page range. Collections with more than 50 registrations have controls above and below the rows. Previous and Next update the run URL. Browser Back and Forward return to the preceding artifact page. Select **Refresh artifacts** to reread the current page. Expand **SHA-256** to read the full digest, then select **Copy** for that artifact. The interface confirms the copy without moving focus. The list describes registered metadata. Access through a supported small text preview or verified download checks the stored content against its registered digest.

In **Playground**, use **Find and jump to a feature** to search names and labels. Tab into search, type the name, and press Enter to focus the selected field. Use arrow keys to choose among results and Escape to close them. Jumping leaves values and field order intact. When multiple inputs need correction, the error summary links to each field. The edit count and **Edited** labels reflect input strings that differ from the committed sample. A failed replacement displays the requested row and the retained sample or manual inputs. **Retry row** repeats that specific request.

Use **Jump to prediction actions** to reach Predict and Reset from the top of a long form. After a valid computation, **View computed result** moves focus to its result. The recorded validation prediction and computed receipt remain separate.

## Read prediction and artifact identities

Prediction Explorer rows use zero-based positions from the saved snapshot.
Probability displays describe model output. Calibration quality requires
separate evidence. In a Registry decision path, the observed class and
recorded correctness come from the verified validation row. Recorded inputs
are snapshot values, while effective values are those used in the evaluator's
branches. The numerical export SHA-256 identifies the Playground evaluator's
input. The Registry lists the fitted artifact SHA-256 separately. A checksum
verifies byte integrity. Loading a pickle can execute code, so only load
one from a source you trust.

## Configure Studio and reopen a saved job

Choose an exact dataset version and a target. The features list shows
header columns other than that target. Select all eligible appends columns
in snapshot order after any existing manual choices. Above 64 available
columns, choose features individually. Clear selection removes the entire
feature list. The worker verifies numeric features and class counts.

Saved jobs retain the exact run ID and terminal diagnostic. Completed
evaluations show the recorded recipe and held-out count. The new training
configuration beside the saved result is a separate draft. Use the run
configuration link to inspect settings that belonged to the saved job.
