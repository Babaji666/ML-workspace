from test_discovery import client, snapshot  # noqa: F401


def test_searchable_identity_and_parent(client, tmp_path):  # noqa: F811
    version = snapshot(client, tmp_path)
    parent = client.create_run(version["id"])
    client.finish_run(parent["id"])
    child = client.create_run(version["id"], parent_run_id=parent["id"])
    label = client.run_detail(parent["id"])["display_label"]
    assert client.list_runs(q=label)["items"][0]["id"] == parent["id"]
    row = client.list_runs(q=child["id"])["items"][0]
    assert row["parent_label"] == label
    assert row["reproduction_summary"]["reason"] == "unfinished"
    assert client.run_detail(parent["id"])["reproduction_summary"] is None


def test_metric_catalog_and_workspace_scope(client, tmp_path):  # noqa: F811
    run = client.create_run(snapshot(client, tmp_path)["id"])
    client.log_values(run["id"], metrics={"accuracy": 95, "rmse": 0})
    result = client.http.get("/api/v1/metric-keys?limit=1&offset=1").json()
    assert result["items"] == [{"name": "rmse"}]
    assert result["total"] == 2
    assert client.http.get("/api/v1/workspace").json()["preference_scope"]
