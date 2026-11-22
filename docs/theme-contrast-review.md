# Theme contrast follow-up

| Axe review cause | Independently measured and passed | Real problem |
|---|---:|---:|
| Gradient | 64 | 0 |
| Partially obscured text | 16 | 2 |
| Unicode glyph | 16 | 0 |
| Short text | 0 | 6 |
| Total | 96 | 8 |

Measured computed foreground colors against composited ancestor background colors in Chromium. Both gradient stops were checked at 4.5:1, including headings outside the explorer. Short comparison badge B measured 4.15:1. The two table labels were occurrences of the already identified 4.37:1 table color. The procedure was a separate measurement of axe review cases.

| Theme | Width | View | Cause | Text | Selector | Worst ratio | Target | Result |
|---|---:|---|---|---|---|---:|---:|---|
| light | 360 | runs | bgGradient | Experiment explorer | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | experiments | bgGradient | Experiments | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets | bgGradient | Dataset library | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 360 | help | bgGradient | Help center | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | qa | bgGradient | Workspace Q&A | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | missing-route | bgGradient | Page unavailable | h1 | 6.56 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | bgGradient | iris | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(1) > td:nth-child(5) > .column-findings > small | 7.25 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(2) > td:nth-child(5) > .column-findings > small | 7.25 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(3) > td:nth-child(5) > .column-findings > small | 7.25 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(4) > td:nth-child(5) > .column-findings > small | 7.25 | 4.5 | untestable by axe, independently measured |
| light | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(5) > td:nth-child(5) > .column-findings > small | 7.25 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare?left=<fixture>&right=<fixture> | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | +8.3333 pp | tr:nth-child(1) > td:nth-child(4) > .rv-delta | 15.41 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | +0.077 | tr:nth-child(2) > td:nth-child(4) > .rv-delta | 15.41 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | Preprocessing parameters | tr:nth-child(4) > th[scope="row"] | 4.37 | 4.5 | real problem |
| light | 360 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | compare?left=<fixture>&right=<fixture> | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | Preprocessing parameters | tr:nth-child(4) > th[scope="row"] | 4.37 | 4.5 | real problem |
| light | 360 | runs/<fixture>?tab=overview | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=configuration | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=lineage | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(2) | 6.59 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(4) | 6.59 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=charts | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=artifacts | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | runs/<fixture>?tab=logs | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 360 | Search workspace | nonBmp | ↑ | span:nth-child(1) > kbd:nth-child(1) | 5.20 | 4.5 | untestable by axe, independently measured |
| light | 360 | Search workspace | nonBmp | ↓ | kbd:nth-child(2) | 5.20 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs | bgGradient | Experiment explorer | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | experiments | bgGradient | Experiments | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | datasets | bgGradient | Dataset library | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | compare | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | compare | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 1366 | help | bgGradient | Help center | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | qa | bgGradient | Workspace Q&A | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | missing-route | bgGradient | Page unavailable | h1 | 6.56 | 4.5 | untestable by axe, independently measured |
| light | 1366 | datasets?version=<fixture> | bgGradient | iris | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | compare?left=<fixture>&right=<fixture> | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 1366 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | compare?left=<fixture>&right=<fixture> | shortTextContent | B | .rv-picker-b > .rv-pickhead > .rv-side | 4.15 | 4.5 | real problem |
| light | 1366 | runs/<fixture>?tab=overview | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=configuration | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=lineage | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(2) | 6.59 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(4) | 6.59 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=charts | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=artifacts | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | runs/<fixture>?tab=logs | bgGradient | Stochastic gradient classifier | h1 | 6.11 | 4.5 | untestable by axe, independently measured |
| light | 1366 | Search workspace | nonBmp | ↑ | span:nth-child(1) > kbd:nth-child(1) | 5.20 | 4.5 | untestable by axe, independently measured |
| light | 1366 | Search workspace | nonBmp | ↓ | kbd:nth-child(2) | 5.20 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs | bgGradient | Experiment explorer | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | experiments | bgGradient | Experiments | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets | bgGradient | Dataset library | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | help | bgGradient | Help center | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | qa | bgGradient | Workspace Q&A | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | missing-route | bgGradient | Page unavailable | h1 | 5.69 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | bgGradient | iris | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(1) > td:nth-child(5) > .column-findings > small | 10.62 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(2) > td:nth-child(5) > .column-findings > small | 10.62 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(3) > td:nth-child(5) > .column-findings > small | 10.62 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(4) > td:nth-child(5) > .column-findings > small | 10.62 | 4.5 | untestable by axe, independently measured |
| dark | 360 | datasets?version=<fixture> | elmPartiallyObscured | Clear | tr:nth-child(5) > td:nth-child(5) > .column-findings > small | 10.62 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | +8.3333 pp | tr:nth-child(1) > td:nth-child(4) > .rv-delta | 13.73 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | +0.077 | tr:nth-child(2) > td:nth-child(4) > .rv-delta | 13.73 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | Preprocessing parameters | tr:nth-child(4) > th[scope="row"] | 12.19 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | compare?left=<fixture>&right=<fixture> | elmPartiallyObscured | Preprocessing parameters | tr:nth-child(4) > th[scope="row"] | 12.19 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=overview | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=configuration | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=lineage | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(2) | 7.09 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(4) | 7.09 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=charts | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=artifacts | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | runs/<fixture>?tab=logs | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 360 | Search workspace | nonBmp | ↑ | span:nth-child(1) > kbd:nth-child(1) | 6.68 | 4.5 | untestable by axe, independently measured |
| dark | 360 | Search workspace | nonBmp | ↓ | kbd:nth-child(2) | 6.68 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs | bgGradient | Experiment explorer | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | experiments | bgGradient | Experiments | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | datasets | bgGradient | Dataset library | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | compare | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | help | bgGradient | Help center | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | qa | bgGradient | Workspace Q&A | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | missing-route | bgGradient | Page unavailable | h1 | 5.69 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | datasets?version=<fixture> | bgGradient | iris | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | compare?left=<fixture>&right=<fixture> | bgGradient | Compare runs | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=overview | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=configuration | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=lineage | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(2) | 7.09 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=lineage | nonBmp | → | .map-arrow:nth-child(4) | 7.09 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=charts | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=artifacts | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | runs/<fixture>?tab=logs | bgGradient | Stochastic gradient classifier | h1 | 6.37 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | Search workspace | nonBmp | ↑ | span:nth-child(1) > kbd:nth-child(1) | 6.68 | 4.5 | untestable by axe, independently measured |
| dark | 1366 | Search workspace | nonBmp | ↓ | kbd:nth-child(2) | 6.68 | 4.5 | untestable by axe, independently measured |

## Token extraction evidence

Captured the same seeded workspace before and after extraction at 1366×768. PNGs were byte-identical in all 18 pairs. In each theme, the captured views were Runs, Experiments, Datasets, Compare, Help, Q&A, run lineage, run charts and dataset details. Captures and SHA-256 values are under the ignored work/theme-audit directory.

## Contrast corrections

| Foreground role | Light before | Light after | Contrast before | Contrast after |
|---|---|---|---:|---:|
| Table labels | `#737387` | `#707083` | 4.37:1 | 4.57:1 |
| Section labels | `#8267aa` | `#7d62a4` | 4.37:1 | 4.71:1 |
| Workspace breadcrumb | `#85869a` | `#6e7081` | 3.57:1 | 4.89:1 |
| Comparison badge B | `#337969` | `#285f4d` | 4.15:1 | 5.97:1 |

Baseline targeted checks reported 126 low-contrast or unmeasurable focus indicators in light mode and 12 in dark mode, 10 low-contrast input boundaries and five native checkboxes per matrix cell, and three low-contrast placeholders per light-mode cell and five per dark-mode cell. Focus was measured on the focused element initially. Final measurement also recognizes the focus outline of a containing search or select control. Baseline status text passed.

| Targeted role | Before | After | Measured minimum after |
|---|---|---|---|
| Light focus outline | `#9e79f2`, compound control `#a38acb` | `#7650bf` | 5.01:1 |
| Dark focus outline | Same original values | `#baa2f5` | 5.42:1 |
| Input and checkbox borders | Multiple light and dark borders and native checkbox appearance | `#81837c` | Light 3.84:1, dark 4.05:1 |
| Placeholder foreground | Search `#777a88` and browser defaults | Light `#64665f`, dark `#b4b5af` | Light 5.82:1, dark 7.53:1 |
| Disabled Compare | Control opacity 0.5 | Muted text on the subtle surface | Light 5.20:1, dark 6.68:1 |

Completed uses `#285f4d` in light mode and `#9de4c6` in dark. Running uses `#765218` and `#f1ce90`. Failed uses `#963c50` and `#ffb6c2`. The comparison banners use the compatible and caution colors. Review failed runs uses the failed token. The heading fill remains metallic and has a single switch to solid ink.

History lines use dash patterns and point shapes alongside color. Score bars use direct labels and numeric values. The named lineage nodes and arrows provide direction and identity. The export check composites the downloaded dark PNG over white in Chromium and verifies the opaque graphite background and light chart text pixels.
