# Contributing

Run commands from the project root. Use Python 3.12, uv, and a local filesystem that supports hard links. On Windows, stop your development API before syncing if it holds the `mlw.exe` launcher open.

```powershell
uv sync --locked --extra dev --extra ml --python 3.12
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests examples
.\.venv\Scripts\ruff.exe format --check src tests examples
```

Install the ML extra for the full suite. The training integration test is skipped without scikit-learn. Tests use temporary workspaces, and the installed CLI tests start their own API on localhost. The current Starlette test client can emit an httpx deprecation warning.

## Dashboard development

Use Node 22.12 or later and the Python environment above. From the project root, run the browser checks against the built interface.

```powershell
Push-Location frontend
npm ci
npx playwright install chromium
npm run format:check
npm run build
npm run test:browser
Pop-Location
```

The build type-checks the source and replaces the bundle under `src/ml_workspace/static/`. Commit the source, lockfile and updated bundle together. Git checks out text as LF, uses CRLF for Windows batch scripts, and preserves binary files byte-for-byte. Keep third-party notices with distributed assets. End users only install the Python package.

Playwright starts an isolated local workspace on port 18546, trains two Wine baselines and a 20-epoch Iris classifier, and adds an intentionally incompatible split and a real failed fit. To use another free port, set `$env:MLW_TEST_PORT` first. No user workspace is needed. For distribution checks, build a source distribution with `uv build --sdist`, then pass that archive to `uv build --wheel` to exclude stale files from previous local builds. Install the resulting wheel with the ML extra in a fresh environment and open its dashboard against a temporary workspace. Compare its bundled assets with the production build and confirm that the database migrations are present.

## Checks by change

| Change | Evidence to record |
| --- | --- |
| CLI or SDK | Exercise the changed command or method through the local API. Update the corresponding usage example. |
| Database or storage | Verify the fresh-workspace and upgrade paths using temporary or copied data. Exercise relevant failure and retry cases. |
| Training or evaluation | Verify the dataset digest, split identity, and metric definition. Keep held-out rows outside model selection. |
| API contract | Check the generated OpenAPI schema and exercise changed responses. Update the API reference. |
| Dashboard | Run the TypeScript build and Chromium workflow tests. Check the changed view on a narrow screen, with missing evidence and with a fresh or older workspace. |
| Documentation only | Check local links and compare changed commands or claims with the current implementation. |

## Closing a checkpoint

1. Run the relevant checks and record actual outcomes, including skipped checks and limitations.
2. Update the reference pages affected by the change. Add an architecture decision record for durable changes to data, interfaces, or deployment and document the reasoning.
3. Update the current handoff and append an entry in [the checkpoint log](docs/checkpoints.md). Update [the development plan](docs/development-plan.md) if scope or acceptance criteria changed.
4. Keep the owner's project memory current with a short pointer to the repository record.

Keep workspaces, virtual environments, temporary build directories, test artifacts and private data outside source history. The distributed dashboard bundle is versioned. See the project's [Git ignore rules](.gitignore).

## Standing engineering and optimization policy

- Write focused failing regressions for confirmed defects before changing behavior. Reproduce the failure and preserve diagnostics. Use disposable workspaces for destructive, security and stress checks.
- Freeze the relevant benchmark baseline, comparison method and acceptance thresholds before production edits. Reuse fixtures and control workload and environment. Attribute a measured bottleneck before choosing an optimization. Preserve raw results, existing thresholds and unresolved findings.
- Optimize within the approved scope. Preserve scientific results, exact evidence, security boundaries, API and historical compatibility, and structural budgets such as Explorer query count. Report unexplained variation and any failed or unavailable check.
- At significant checkpoints, complete safety, regression and compatibility verification and document acceptance. Apply one consolidated qualification when appropriate. An unresolved mandatory failure blocks activation, publication or advancement. Confirm the tested runtime matches the candidate and rehearse rollback before refreshing an owner service.

### Browser worker identity

For a development environment outside the default `.venv`, set `$env:MLW_TEST_PYTHON = (Resolve-Path .stage7-venv/Scripts/python.exe).Path` at the checkout root before entering `frontend`. The fixture starts in isolated mode, the same mode used by the rerun subprocess. It checks the package version and the resolved local runner and recipe sources against this checkout before seeding a disposable workspace. An archived rc6 wheel shares the version number and has different source identity.

Every significant implementation checkpoint requires a safety audit, regression tests, a compatibility rehearsal and documented acceptance results. Resolve failing mandatory checks before advancing.
