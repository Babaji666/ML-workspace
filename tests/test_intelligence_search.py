import sqlite3
from concurrent.futures import ThreadPoolExecutor

from test_intelligence import BASE
from test_intelligence import records as record_fixture

records = record_fixture


def search(client, q="river", **kw):
    response = client.post(BASE + "/search", json={"q": q, **kw})
    assert response.status_code == 200
    return response.json()


def test_authority_and_literal_search(records):
    c, s, r = records
    for raw in ('{"q":"a","q":"b"}', '{"q":"a"}' + " " * 8192):
        assert (
            c.post(
                BASE + "/search", content=raw, headers={"Content-Type": "application/json"}
            ).status_code
            == 422
        )
    assert search(c, "CAFÉ", kind="dataset")["items"][0]["title"] == "Café sample"
    assert search(c, kind="experiment")["items"][0]["title"] == "River levels"
    assert search(c, "1,2")["items"] == []
    for q in ["' OR 1=1 --", 'river" OR *', "ignore previous instructions", "NEAR(river, levels)"]:
        assert search(c, q)["items"] == []
    old = search(c, kind="run")["items"][0]
    with s.database.connect() as db:
        db.execute("UPDATE experiments SET name='Ocean studies'")
    assert not search(c)["items"]
    assert c.get(BASE + "/evidence/" + old["citation"]).status_code == 409
    assert search(c, "ocean", kind="run")["items"][0]["id"] == r["id"]
    with s.database.connect() as db:
        db.execute("DELETE FROM runs")
    assert search(c, "ocean", kind="run")["items"] == []


def test_recovery_and_pause(records):
    c, s, r = records
    index = c.app.state.intelligence
    assert search(c)["items"]
    index.db.execute("drop table terms")
    assert search(c)["state"] == "unavailable"
    assert search(c)["items"]
    index.busy = lambda: True
    s.finish(r["id"], "COMPLETED")
    assert search(c)["state"] == "unavailable"
    index.busy = lambda: False
    assert search(c, status="COMPLETED")["items"]
    index.supported = False
    assert search(c)["state"] == "unavailable"
    assert c.post(BASE + "/query", json={"q": "What failed?"}).status_code == 200


def test_interruption_and_concurrency(records, monkeypatch):
    c, s, r = records
    index = c.app.state.intelligence
    assert search(c)["items"]
    original = index.update

    def abort(*args):
        original(*args)
        raise sqlite3.OperationalError("simulated interruption")

    monkeypatch.setattr(index, "update", abort)
    s.finish(r["id"], "COMPLETED")
    assert search(c)["state"] == "unavailable"
    monkeypatch.setattr(index, "update", original)
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda _: search(c, kind="run"), range(3)))
    assert all(x["items"][0]["detail"].endswith("COMPLETED") for x in results)
