"""Run after starting `mlw serve`. These illustrative values do not train a model."""

from pathlib import Path

from ml_workspace import Client

with Client() as client:
    version = client.ingest_csv(Path(__file__).with_name("data.csv"), name="first-dataset")
    run = client.create_run(version["id"], experiment="first-experiment")
    try:
        client.log_values(run["id"], parameters={"seed": 42}, metrics={"example_score": 0.75})
    except Exception:
        client.finish_run(run["id"], status="FAILED")
        raise
    client.finish_run(run["id"])
    print(client.get_run(run["id"]))
