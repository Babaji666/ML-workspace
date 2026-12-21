# Stage 10D reviewer instructions

**Status:** Installed candidate and development rehearsal ready. Independent
freeze, scoring approval and findings are pending. Scientific acceptance is
defined by the [Stage 10D protocol](stage10d-qualification.md) and
[C3 freeze](c3-freeze.md). Historical 0/3 explanations and 1/4 lexical
complete evidence sets remain adverse results.

## 1. Owner and reviewer

| Person | Action |
| --- | --- |
| Owner | Nominate someone who did not develop or tune this candidate. Give them the wheel, matching sdist, reviewer helper archive, candidate identity below and these instructions. Arrange a private return channel. Approve one scoring run after receiving the freeze receipt. |
| Reviewer | Use a fresh, synthetic or explicitly approved dataset collection. Keep source families disjoint from the development corpus. Keep questions, grades, expected claims and raw outputs outside the shared checkout. Freeze expectations and authorizations before inspecting any answers. |
| Engineering | Provide the candidate and capture procedure. Rehearse using development data only. Before scoring, receive hashes, counts, versions and intended coverage. After scoring, assess the signed summary and its evidence links. |

Do not use the owner workspace, developer fixtures or historical held-out
cases as the new independent set. Keep the original historical sets intact.
Avoid sharing ground truth or raw packets with development before scoring.
Record reviewer independence, scope, source disjointness, exact exclusions,
claim and refusal criteria, positive relevance grades, evidence roles,
authorization and denominators. Freeze those items before approval. Use the
frozen C3 design of 24 disjoint held-out questions and retain the established
thresholds. If proposed coverage differs, seek approval before capture and
report the gap. Preserve mixed supported/refused claims and cases that need
multiple independent records.

The pre-run receipt should contain reviewer name, date, case and stratum
counts, planned exclusions, exact artifact and settings identities, and
SHA-256 digests of the private corpus and judgments. The reviewer keeps the
actual cases and judgments. Obtain owner approval on that receipt.

## 2. Candidate and disposable environment

- Source: 19062fb5cf5d060bd75295a883700e74826f261b. Version: 0.2.0rc7.dev1.
- Wheel: ml_workspace_local-0.2.0rc7.dev1-py3-none-any.whl, SHA-256
  c643b3f66dbf2716c5a4d4ad4aae57659456e14d082583f286fa1a22f4a7566f.
- Sdist: ml_workspace_local-0.2.0rc7.dev1.tar.gz, SHA-256
  d4078dc9c1e8b3503acaa16ea97d586f59a7c14456dc43f76bc1ff874710727d.
- Helper archive: reviewer-helpers.zip, SHA-256
  d2c8a6170d6f3b045a6fd98898f436cff6163e7c16c116329dae1cc227d3c1f9.
- Rehearsal: Windows, CPython 3.12.10 and SQLite 3.49.1, disposable no-dependency wheel install
  with the existing locked dependency environment. The local evidence
  manifest records exact versions and helper identities. A reviewer with
  a different environment must declare and freeze it before scoring.

Copy the artifacts and helper archive out of the local evidence directory. Verify hashes with
`Get-FileHash -Algorithm SHA256`. Extract the separate reviewer helper archive to obtain the matching
`scripts/stage10d_capture.py` and `scripts/c3_claim_scoring.py`.
Install the wheel into an approved disposable Python environment with the
pinned base dependencies already available. For example, with the points
below confirmed, use `uv pip install --offline --no-deps --python $python
$wheel`. Verify `python -I -c "import ml_workspace; print(ml_workspace.__file__)"`
resolves to the installed package, outside the extracted source tree.
Dependency acquisition or a new platform needs separate review. No ML extra,
Ollama, model download, serve process or physical networking step is needed.

Freeze a manifest of all logical workspace snapshot files and their digests,
the input cases and settings, the helper hashes, Python and package versions,
and the exact policy and ranking settings. Keep the source snapshot read-only
and use a fresh disposable copy for each approved run or matched arm. A
workspace identity depends on the database path and file identity. Capture
and reopen on the same copy. Retain the snapshot manifest and the captured
workspace identity so a relocated copy need not pretend to have the old
citation address.

## 3. Capture one approved case

Use the supplied `capture_one.py` after verifying its digest against
`candidate-identity.json`. The listing below gives the complete procedure. It calls
the existing helper. The input case JSON contains `request` (the Stage 10D
packet request object) and `permitted` (a list of objects with `kind`, `id`,
`field` and `digest`, with explicit null for an identity with no digest).
Freeze this list from approved source projections before seeing any result.
It is an audit allowlist. It does not filter the API corpus or authorize new
sources. For restricted-source tests, use the existing approved authorization
fixture or enforcement path and record it separately. An audit refusal alone
is not proof that the endpoint withheld the evidence.

```python
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from ml_workspace.api import create_app
from ml_workspace.storage import Workspace

source, workspace, case_path, output_path = (
    Path(value).resolve() for value in sys.argv[1:]
)
sys.path.insert(0, str(source))
from scripts.stage10d_capture import capture_case

case = json.loads(case_path.read_text(encoding="utf-8-sig"))
allowed = {
    (item["kind"], item["id"], item["field"], item["digest"])
    for item in case["permitted"]
}

def authorize(evidence):
    return (evidence.kind, evidence.id, evidence.field, evidence.digest) in allowed

# Refuse to overwrite a previous attempt, including a failed one.
with output_path.open("x", encoding="utf-8") as output:
    try:
        app = create_app(Workspace.open(workspace).root)
        with TestClient(app) as client:
            fetch = lambda path: client.get(path).raise_for_status().json()
            build = fetch("/api/v1/build")
            cap = fetch("/api/v1/intelligence/capabilities")
            studio = fetch("/api/v1/studio/recipes")
            assert build["workspace_schema"] == 5
            assert cap["semantic"] is False and cap["generated"] is False
            assert studio["enabled"] is False
            result = capture_case(client, case["request"], authorize=authorize)
        json.dump({"build": build, "capabilities": cap, **result},
                  output, ensure_ascii=False, indent=2)
    except Exception as error:
        json.dump({"capture_error": type(error).__name__, "detail": str(error)},
                  output, ensure_ascii=False, indent=2)
        raise
```

With the approved case manifest in place and all input hashes checked, set
these variables to paths in the reviewer's private test directory. Use a new
output filename per case.

```powershell
$kit = 'C:/Review/stage10d-kit'
$python = 'C:/Review/runtime/Scripts/python.exe'
$workspaceCopy = 'C:/Review/private/disposable-workspace'
$caseJson = 'C:/Review/private/case-001.json'
$newOutputJson = 'C:/Review/private/case-001-capture.json'
$extractedHelpers = Join-Path $kit 'helpers'
Expand-Archive -LiteralPath (Join-Path $kit 'reviewer-helpers.zip') -DestinationPath $extractedHelpers
$captureOne = Join-Path $kit 'capture_one.py'
& $python -I $captureOne $extractedHelpers $workspaceCopy $caseJson $newOutputJson
```

Extract helpers once per kit. Use the verified installed Python environment. The ASGI client is
in-process and does not open a listener. The helper requests one packet with
tracing off and accepts only structured or lexical routes. Keep failures,
timeouts and incomplete runs as evidence. Do not retry against a modified
candidate or corpus. Document and seek approval for any new run.

## 4. Score privately and return results

Use the [scoring worksheet](stage10d-scoring-worksheet.md). Compare every
claim and refusal against the frozen labels. Citation status comes from the
capture audit. Use the existing C3 scoring helpers for discovery and evidence
roles, and evaluate context packing separately on the frozen inputs. No
synthetic lexical result substitutes for an unqualified semantic arm.

Return a signed summary privately to the owner after scoring. Attach the
freeze receipt, candidate identity, aggregate worksheet rows with denominators,
opaque case IDs for failures and exclusions, and a manifest of private output
hashes and access locations. State which requirements passed, failed or were
unmeasured or inapplicable. The owner should provide that summary for
assessment. Share minimal case excerpts only after the evaluation boundary,
with reviewer and owner approval as needed. Keep protected source material,
raw packets and the holdout key under reviewer control.
