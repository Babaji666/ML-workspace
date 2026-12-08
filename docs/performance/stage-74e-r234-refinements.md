# Focused artifact and Playground refinements for review

The attached images show a possible hierarchy and density. The implemented MLW tokens, shared controls, scientific terminology, exact identity and the accepted 1366 px and 360 px layouts are authoritative. This proposal has no production UI edits.

## Artifacts

[Current desktop](../images/stage-74e-r234/after-dark-1366-artifacts.png) · [Current mobile](../images/stage-74e-r234/after-light-360-artifacts.png) · [Digest disclosure](../images/stage-74e-r234/after-dark-360-artifact-page-digest.png) · [Page navigation](../images/stage-74e-r234/after-light-1366-pagination.png)

~~~text
Desktop
Saved artifacts                              Refresh artifacts
58 registered artifacts
Showing 51–58 of 58                          Previous  2 / 2  Next
Name and identity                                       Actions
split.json
920 B · ▸ SHA-256                          Preview    Download
…
Showing 51–58 of 58                          Previous  2 / 2  Next
Artifact content is verified when accessed.

Mobile
Saved artifacts                 Refresh
58 registered artifacts
51–58 of 58                 Prev · Next
split.json
920 B · ▸ SHA-256
[Preview] [Download]
…
51–58 of 58                 Prev · Next
~~~

Tighten desktop row padding using existing tokens and align name, compact identity and controls. Preserve names in accessible text, wrap long paths where necessary and keep mobile touch targets at 44 CSS pixels where practical. Add the top pager only for long collections, with the bottom pager retained. Both read the same offset and exact page response, use separate accessible group names, and share one status announcement. Preserve Back/Forward, clamping, loading, retry and focus across the page change. A disclosure reveals the full SHA-256; use a concise visible Copy while preserving an accessible name tied to the artifact. Copy confirmation must be accessible without moving focus. Show Preview only for supported small text; keep download attached to the verified run-scoped route.

Acceptance covers 0, 1, 50, 51 and 10,000+ exact counts, both pagers, alternate page sizes only where API supports them, concurrent refresh and stale navigation, copied digest byte identity, preview-close focus, sticky header and Back/Forward on both widths/themes and native 200% zoom. Use no duplicate live status messages. Require no full detail or unrelated request. Bench load and render changes independently.

## Playground

[Current desktop](../images/stage-74e-r234/after-light-1366-playground.png) · [Current mobile search](../images/stage-74e-r234/after-dark-360-feature-search.png) · [Current linked validation](../images/stage-74e-r234/after-dark-360-error-navigation.png) · [Current sample recovery](../images/stage-74e-r234/after-dark-360-sample-recovery.png)

~~~text
Desktop
Model inputs · Validation row 86 · 13 features        2 edited
[Find and jump to a feature]
2 inputs require correction
Alcohol · Invalid number                                →
Malic acid · Required value                              →
Alcohol [bad] · Edited          Malic acid [ ] · Edited
Enter a finite decimal.         Enter a value.
Training range …                Training range …
[Jump to actions]       [Reset to sample] [Predict]
                         [View computed result] after a valid receipt

Mobile
Model inputs
Validation row 86 · 13 features · 2 edited
[Find and jump to a feature]
[Jump to actions]
2 inputs require correction
Alcohol · Invalid number →
Malic acid · Required value →
Alcohol [bad]
Edited · Enter a finite decimal.
Training range …
…
[Reset to sample] [Predict]
[View computed result] when available
~~~

Use the committed sample and existing exact input-string comparison for the total edited count. Preserve the per-field marker. When there is no committed sample, avoid an edited-from-sample count. For replacement failure show the requested row, the retained row and a Retry specific to the failed selection. Never imply that the request replaced current values. Compact each summary error to the feature label and actionable reason, with the exact syntax and range near the field. Distinguish a missing token from invalid JSON numeric syntax without changing server validation or coercing values. Preserve signed zero, underflow, non-finite rejection, exact receipt identity and distinct recorded/computed results.

Align feature suggestions with existing focus tokens and expand option hit areas on small screens. In the accepted mobile capture the search outline sits close to the match count. Give the status and options room below the existing ring, and keep neighboring controls readable when the browser clear action is visible. Show the underlying name or ordinal when needed for disambiguation. Keep all fields mounted so browser Find works. A jump to Predict and Reset near the form header can help long forms without adding duplicate submissions. Keep actions disabled only for the existing validation or transition reasons. Announce completion using the existing status and offer a focusable explicit jump to the computed result when the receipt matches the current input. Avoid stealing focus on late results. The remembered sample and any scroll/focus destination must remain visible below the sticky header.

Acceptance covers 13, 64 and 256 ordered fields, the existing at-most-five-interaction bound, actual 200% zoom, narrow touch targets, duplicate names, stale search, failed replacement with edits, exact messages and receipts, and corrected focus after predict/reset. Run both themes, authoritative native 200% browser zoom and screen-reader sessions separately. The global sidebar and command palette retain their existing boundary. These exact refinements require explicit approval.
