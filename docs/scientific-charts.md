# Inspect recorded measurements

Use **Compare runs → Compare scores visually** for final scores, **Run detail → Charts** for measurements taken during training, and **Datasets → a snapshot → Explore value distribution** for CSV values. Each figure opens on request. **Export PNG** saves the current figure with axes and its run or snapshot reference.

## Reopen the local Iris demonstration

The project checkout can keep a dedicated example workspace under `work/iris-chart-demo`. To reopen an existing demonstration after restarting the computer, run the following from the project root, then open [the demo dashboard](http://127.0.0.1:8001/). Choose the Iris run and its **Charts** tab.

```powershell
.\.venv\Scripts\mlw.exe serve --workspace work\iris-chart-demo --port 8001
```

For a fresh checkout, first initialize that directory with `mlw init --workspace work/iris-chart-demo`. Start its server and run the example below once with `--url http://127.0.0.1:8001` to populate it. The ordinary workspace uses port 8000.

## Read a score comparison

Select a baseline and candidate. The comparison API checks both runs before offering a chart. Validation accuracy uses a fixed axis from 0% to 100%. Macro-F1 uses 0 to 1 and gives each class equal weight. The exact displayed scores sit below the bars. Use the comparison table for the signed difference. An incompatible pair has a written reason and individual recorded scores only.

## See a real learning curve

With the local API running, execute this command from the checkout in a second PowerShell terminal. It creates one new Iris snapshot and run in the workspace served at the selected URL.

```powershell
.\.venv\Scripts\python.exe examples\learning_curve\train.py
```

Open the URL printed by the script. The example uses scikit-learn's bundled Iris data. It fits the scaler on 90 training rows and measures log loss and accuracy after each of 20 training passes on those rows and a separate 30-row validation set. It keeps 30 test rows out of fitting and scoring. Log loss measures how much probability the classifier assigned to the correct class. Smaller values are better. One epoch is a pass through the training rows. [Example source](../examples/learning_curve/train.py)

Choose a measurement, then point at the plot or move the step slider with the arrow keys. Choose **Linked measurement** to open a second plot with its own vertical scale. Both plots share the horizontal window, cursor, and step readout. Check a series to show it, or clear it to hide it. Zoom around the inspected step, then use the pan buttons or drag the plot. Reset restores the full range. Positive, unbounded measurements also offer a logarithmic vertical scale. The slider announces the recorded step, and the tables show the exact parsed values at that step. On short histories, the second series uses a larger hollow marker to help distinguish coincident points. **Export PNG** captures the selected metric, range, units, theme and visible series. The original JSON remains available under **Artifacts**.

## Record history from another training script

Attach a UTF-8 JSON file named `metric-history.json` with `client.log_artifact(run_id, path)` before finishing the run. Use the ordinary scalar metrics API for final results. The training process supplies the measurements and their units.

This small **format example** contains a missing validation observation at step 4.

```json
{
  "version": 1,
  "step_label": "Iteration",
  "steps": [1, 4, 10],
  "metrics": [
    {
      "name": "Log loss",
      "unit": "number",
      "series": [
        {"name": "Training", "values": [0.82, 0.67, 0.55]},
        {"name": "Validation", "values": [0.87, null, 0.62]}
      ]
    }
  ]
}
```

- Supply 1–5,000 strictly increasing, nonnegative JavaScript-safe integer steps. The horizontal axis uses their numeric spacing.
- Each series has one entry per recorded step. Use a finite number or `null` for a missing observation. The plot leaves gaps and shows a single observation as a point.
- Use `fraction` for a bounded 0–1 score, `percent` for 0–100, and `number` for other measurements. Training and validation series within one metric must use the same unit.
- A file can contain 1–12 uniquely named metrics, each with 1–8 uniquely named series. Names and the step label accept up to 100 characters after trimming. Interactive previews are limited to 1 MiB.
- A run with only final scores shows those scores and explains the missing history. A malformed or oversized history has an explicit diagnostic. Existing Wine runs can still be compared and reproduced with the supported Wine recipe. The Iris example can be run again from the command above.

## Read a dataset distribution

Choose a numeric column and the number of value ranges. Bar height counts finite observations in that range. The view reports blanks and non-finite values separately. Expand **Exact ranges and counts** to read every boundary and count. Each bin includes its lower edge, and the final bin includes the maximum. Identical observations occupy one bin. Near floating-point precision limits the result may contain fewer distinct ranges than requested. [API reference](api.md)

## Trace a result to its source

Open **Run detail → Lineage** and select a dataset, configuration, run, output or rerun. The inspector shows the IDs, settings or file fingerprints that belong to that selection. The expandable **Reproducibility record** collects the recorded evidence. A matching parent score check means the recorded rerun agreed within its documented tolerance. Available code and model fingerprints identify saved bytes. A missing field is displayed as unrecorded. [Comparison and rerun rules](comparison-and-rerun.md)
