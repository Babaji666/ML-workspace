# Theme contrast baseline · 2026-11-23

Theme baseline commit: `8abb212` on `theme-audit`. Measured with Chromium and the seeded browser fixture. The audit enables CSP bypass in its browser context for scanner injection. The application still serves its normal CSP.

| Theme and viewport | States scanned | Axe violations | Nodes needing review |
|---|---:|---:|---:|
| Light 360×800 | 19 | 27 | 32 |
| Light 1366×768 | 19 | 46 | 23 |
| Dark 360×800 | 19 | 0 | 29 |
| Dark 1366×768 | 19 | 0 | 20 |

Each group scans the explorer, experiment and dataset catalogs, dataset details, comparison selection and both seeded comparison states, Help, Q&A, unknown-route fallback, all six run tabs, and the import, integrity and search dialogs. Counts are node occurrences across states. Axe reported these three foreground/background pairs as confirmed violations.

| Element | Foreground | Background | Measured | Required | Where observed |
|---|---|---|---:|---:|---|
| Table headers and row labels | `#737387` | `#f8f8fb` | 4.37:1 | 4.5:1 | Explorer, dataset detail, both seeded comparison states |
| Section kicker | `#8267aa` | `#f7f7f4` | 4.37:1 | 4.5:1 | Experiments, datasets |
| Workspace breadcrumb | `#85869a` | `#ffffff` | 3.57:1 | 4.5:1 | Desktop dashboard shell across routes and run tabs |

The separate heading test measured both gradient stops against the explorer canvas. Light mode measured 8.44:1 and 6.11:1. Dark mode measured 6.37:1 and 10.09:1. All four reach 4.5:1 on their respective explorer backgrounds.

The standalone matrix and gradient ran in 19.3 seconds including fixture startup. The four matrix test bodies totaled 12.8 seconds in that run. The contrast tests failed in both light-mode groups and passed in both dark-mode groups. The heading test passed. The pinned development-only dependency is `@axe-core/playwright@4.14.0`. `npm audit` reported 0 vulnerabilities.

The review counts include cases where axe cannot reliably establish contrast. The follow-up audit needs explicit checks for focus rings, control boundaries, mobile navigation while expanded, gradient text on other surfaces, chart marks, and the white-page appearance of exported PNGs. Disabled controls will be checked separately for legibility. The initial source inventory identified literal colors in `style.css`, `workbench.css`, `WorkspaceActions.css`, `runs/styles.css`, and `charts/Figure.tsx`.

In consecutive full-suite runs with the same one-worker configuration, the suite took 47.7 seconds with the audit and 32.4 seconds without it. The measured addition was 15.3 seconds. All 27 pre-existing browser tests passed.
