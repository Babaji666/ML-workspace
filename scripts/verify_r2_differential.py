"""Print stable CSV and discovery results for a baseline/candidate comparison."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from measure_discovery_sql import seed

from ml_workspace.api import create_app
from ml_workspace.errors import InvalidInput
from ml_workspace.profile import histogram_csv, profile_csv
from ml_workspace.service import WorkspaceService
from ml_workspace.storage import Workspace


def csv_results(root):
    cases = {
        "mixed": (
            "\ufeffx,mixed,text,empty\r\n"
            '-0,1,"text\nline",\u2003\r\n'
            '0,x,"text\nline",\r\n'
            '+inf,NaN,"text\nline",\r\n'
            'nan,-INF,"text\nline",\r\n'
            '1.0000000000000002,4,"text\nline",\r\n'
            '1,2,"text\nline",\r\n'
        ),
        "wide_range": "value\n-1.79e308\n0\n1.79e308\n",
        "adjacent": "value\n1\n1.0000000000000002\n1\n",
        "mixed_numeric_styles": "value\n 1_000 \n\t1e3\n\"\"\r\n\u0661\n",
    }
    results = {}
    for name, text in cases.items():
        path = root / (name + ".csv")
        path.write_bytes(text.encode("utf-8"))
        profile = profile_csv(path)
        histograms = {}
        for column in profile["columns"]:
            for bins in (2, 16, 64):
                try:
                    value = histogram_csv(path, column, bins)
                except InvalidInput as error:
                    value = {"error": str(error)}
                histograms[f"{column}:{bins}"] = value
        results[name] = {"profile": profile, "histograms": histograms}
    return results


def discovery(source, root, distribution):
    workspace = root / distribution
    shutil.copytree(source, workspace, ignore=shutil.ignore_patterns(".serve.lock"))
    service = WorkspaceService(Workspace.open(workspace))
    with TestClient(create_app(workspace)) as client:
        first = client.get("/api/v1/runs?limit=1").json()["items"][0]
        seed(service, 200, service.run(first["id"]), distribution)
        with service.database.connect() as conn:
            conn.execute(
                "INSERT INTO metrics VALUES ('r1-run-000050','precise',?)", (0.12345678901234568,)
            )
            conn.execute("INSERT INTO parameters VALUES ('r1-run-000050','model','\"tree\"')")
        queries = [
            "/runs?sort=oldest&offset=50&limit=10",
            "/runs?sort=newest&offset=150&limit=50",
            "/runs?offset=1000",
            "/runs?status=COMPLETED&limit=10",
            "/runs?q=Decision+tree&limit=50",
            "/runs?q=%25_%21",
            f"/runs?dataset_version_id={first['dataset_version_id']}&limit=50",
            f"/runs?parent_run_id={first['id']}",
            "/runs?experiment_id=r1-exp&limit=5",
            "/experiments?limit=50&offset=5",
            "/experiments?q=R1+experiment",
            "/dataset-versions?limit=50&offset=150",
            "/metric-keys?limit=50",
            "/overview",
        ]
        return {path: client.get("/api/v1" + path).raise_for_status().json() for path in queries}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory(prefix="mlw-r2-differential-") as temporary:
        root = Path(temporary)
        results = {"csv": csv_results(root)}
        for distribution in ("single", "many"):
            results[distribution] = discovery(args.workspace, root, distribution)
        print(json.dumps(results, sort_keys=True, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
