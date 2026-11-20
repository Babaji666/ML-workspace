# Decision 003 · Serve the browser dashboard with the Python application

## Context

A student should be able to install the workspace, track training in Python and inspect the result on the same laptop. The existing CLI and SDK already share an API for immutable snapshots, comparison and reproduction. Keeping an independently hosted website running would introduce another deployment and another origin able to request private data.

## Decision

Build React and TypeScript in `frontend/` and include the compiled assets in the Python wheel. FastAPI serves them alongside the local API. The dashboard uses fragment links so bookmarks can reopen a run, a detail tab or a comparison without an additional web router. The lockfile pins the frontend build inputs. Only contributors who change the frontend need Node.

List requests read paginated SQLite metadata. Run detail checks the recorded evidence for that run and reports missing fields independently. The backend owns comparison and reproduction decisions. The UI renders those decisions, including the reasons for withholding differences. Rule-based Q&A reads the same records and links to its evidence.

Browser reruns start the installed, supported Wine recipe in a separate local Python process. The worker connects back to the configured loopback port through the existing SDK, preserving the API as the single writer. A lock limits browser-triggered work to one fit per server. The supported environment is checked before a new run is created. A second concurrent request receives a conflict response.

## Consequences

The Python install provides a working offline interface with the same behavior as the CLI. Frontend changes require rebuilding and verifying the bundled assets. The dashboard is designed for one trusted local user. Remote collaboration and scheduling would require separate decisions about identity, worker isolation and resource limits.

The [dashboard guide](../dashboard.md) describes the user workflow. The [rerun decision](002-supported-reruns.md) defines the evidence required to repeat a fit.
