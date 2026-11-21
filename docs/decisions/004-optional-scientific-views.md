# Decision 004 · Plot recorded evidence on request

## Context

The first Wine recipes save final evaluation scores and exact split records. A fitted estimator can produce those scores without exposing measurements for each iteration. Some training loops, including the Iris example, can report an actual observation after each pass. Dataset requests can also trigger a full scan on a user's laptop.

## Decision

Keep final metrics in their existing scalar API. Producers that can observe training steps attach one versioned history file before finishing the run. Validate units, shape, bounds and missing values before drawing. A shared step index drives both cursors and tooltips in linked plots. Each metric retains its own vertical scale. The comparison API decides whether paired score bars are available. The UI reads lineage from the stored run detail and artifact metadata.

Load the chart renderer from the bundled package when a user opens a figure. Chart.js supports numeric axes and missing observations. Small React controls manage the shared step, window, series visibility, keyboard readout and export. This keeps the distributed application offline and the entry bundle measurable. [Chart.js data structures](https://www.chartjs.org/docs/latest/general/data-structures.html) and [interaction documentation](https://www.chartjs.org/docs/latest/configuration/interactions.html)

The histogram endpoint verifies the immutable CSV, scans the selected column for range and exclusions, and counts finite values in a second streaming pass when needed. It returns counts and edges only. The working memory grows with the requested bin count and a single CSV record. This avoids sending an entire private dataset to the browser for one figure.

## Consequences

Older workspaces open directly. The history artifact records a finished training trace and uses the same immutable storage as other outputs. Long histories need a bounded export within the documented preview limits. Live metric streaming would need its own storage, downsampling and interruption rules. Repeated histogram queries spend local I/O on the requested snapshot. The API can add a digest-keyed cache if measurements justify that complexity. [History and histogram contract](../scientific-charts.md)
