"""Synthetic saved Studio outcomes for the installed handoff checks."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import uvicorn

from ml_workspace.api import create_app
from ml_workspace.studio_recipes import EVIDENCE_NAME
from ml_workspace.studio_runs import claim, fail

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from test_studio_comparison import seed_pair  # noqa: E402


def main(port: int):
    with TemporaryDirectory(prefix="mlw-studio-handoff-") as directory:
        workspace, service, record, _ = seed_pair(Path(directory), ("01", "réussi"))
        completed = record(operation=UUID(hex="a" * 32))
        record(True, operation=UUID(hex="b" * 32))
        missing = record(recipe="logistic", operation=UUID(hex="e" * 32))
        # Remove only the fixture's unique evaluation bytes to exercise the real refusal.
        digest = service.artifact_digest(missing, EVIDENCE_NAME)
        assert digest != service.artifact_digest(completed, EVIDENCE_NAME)
        service.store.path(digest).unlink()

        version = service.run(completed)["dataset_version_id"]
        for digit, reason, message in (
            ("c", "failed", "Fixture fit did not complete."),
            ("d", "cancelled", "Fixture training was cancelled."),
        ):
            operation = UUID(hex=digit * 32)
            claim(
                service,
                operation,
                {
                    "operation_id": str(operation),
                    "dataset_version_id": version,
                    "experiment": "test",
                    "recipe": "decision-tree",
                    "target": "y",
                    "features": ["x"],
                    "seed": 42,
                    "parameters": {"max_depth": 1},
                },
            )
            fail(service, operation.hex, reason, message)
        print("handoff fixture", Path(sys.modules["ml_workspace"].__file__), flush=True)
        uvicorn.run(create_app(workspace.root, local_port=port), host="127.0.0.1", port=port)


if __name__ == "__main__":
    main(int(sys.argv[1]))
