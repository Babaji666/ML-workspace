# Workspace navigation proposal

For review after Stage 7.4d. The current dashboard routes are the compatibility baseline.

## Current workflows

| Surface | Existing behavior | Where context is lost |
| --- | --- | --- |
| [Sidebar and shell](../frontend/src/main.tsx) | Run Explorer, experiments, datasets and comparisons sit together. Help, quality assessment and workspace actions are visible from the shell. The mobile drawer restores focus on close. | The brand routes to Runs. Summary information is distributed between the shell and Explorer. Direct navigation starts a fresh view even when a dataset or run is already in use. |
| [Command palette](../frontend/src/CommandPalette.tsx) | Static destinations coexist with searchable runs, dataset versions and experiments. The palette opens from the shell and supports keyboard selection. | A run result opens the generic run detail. Commands such as opening its predictions or comparing within its experiment require another interaction. Static destinations duplicate the sidebar by design. Their route labels can drift because they are declared separately. |
| [Dataset detail](../frontend/src/DatasetView.tsx) and [catalogs](../frontend/src/Catalog.tsx) | Dataset detail links to filtered runs and a dataset-specific quality check. The experiment catalog links to its runs. | A run opened from a filtered list returns to the generic Explorer through its in-page back link. Browser Back may restore the earlier address. |
| [Run detail](../frontend/src/runs/RunDetail.tsx) | Tabs keep recorded evidence, logs, predictions and the Playground alongside run identity. Run detail links to its dataset and supports compare and parent compare. | A validated row and run already in view could populate the Playground directly. The user currently reselects the row there. |
| [Comparison](../frontend/src/runs/Comparison.tsx) | The ordered pair is encoded in the address. Swap and links back to each run retain full identity. | Returning from one underlying run to the same pair or opening it at the specific inspected prediction takes multiple steps. |

## Proposed information architecture

| Group | Primary destinations | Contextual entry points |
| --- | --- | --- |
| Workspace | Overview, Run Explorer, Experiments, Datasets | Open latest recorded evidence. Filter runs by immutable dataset version or experiment. Return to the originating view. |
| Model Lab | Compare runs, Model registry, Model Playground | From a fitted run or registered model, open Predict, investigate recorded predictions, or launch explainability when supported. Keep analysis in the run/comparison workflow until it has enough cross-run functionality to justify a separate destination. |
| AI and Training | Training Studio, LLM Laboratory, Experiment Analyst | Start a training configuration with a selected dataset version. Compare evaluation artifacts in the LLM Laboratory. Open the RAG-powered Analyst from a run, pair, or experiment, with recorded evidence visible alongside any suggested next step. |
| Resources | Help and Workspace settings | Link help to the active workflow. Keep theme and quick workspace health controls near the shell. Put storage, workspace identity and persistent preferences in settings as that surface develops. |

Reveal destinations as the corresponding capability ships. The attachment is a layout reference. The existing typography, component variants, spacing and theme tokens can carry this hierarchy.

## Carrying context

- Treat the address as authoritative for persistent entity selection. Use typed route builders and stable IDs for experiment, dataset version, run, ordered comparison pair, and model version or digest. Restore context through deep links, reload and browser history. Keep raw feature inputs, receipts and analyst drafts in ephemeral view state.
- Add a short context line under the active page title. Show a readable run or dataset label and allow disclosure/copy of the complete ID. For a comparison, show both roles and preserve their order. Validate the destination capability before enabling any contextual action.
- From a recorded validation row, offer a link that carries run ID and row index. The receiving view re-resolves both against verified evidence. Editing values creates a new computation and leaves the recorded result distinct.
- Centralize static navigation and command metadata as a small route table. The palette can rank contextual commands alongside entity search. Provide fallback search when the selected entity has disappeared or is unavailable.
- Keep mobile navigation inside the existing drawer pattern. Show local actions beside the active entity, use disclosure for secondary evidence, and restore focus to the invoking element after dialogs. Keyboard, both themes, 360 px and 200% browser zoom belong in the acceptance matrix.

## Proposed review sequence

1. Review route and context semantics. Preserve existing hashes and identify canonical links for destinations that gain more than one entry point.
2. Prototype only five connected journeys with real data: dataset version to filtered runs and back, experiment to run, prediction row to Playground, run pair to one inspected prediction and back, and current context to Help.
3. Test keyboard navigation, stale/missing context, deep links, browser history and accessibility before restructuring the sidebar. Review the model, training and analyst destinations as their owning features reach implementation.

This document is a read-only assessment of the running navigation and a design proposal. It has no route or runtime dependency.
