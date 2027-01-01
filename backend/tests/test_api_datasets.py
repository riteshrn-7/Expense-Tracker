from tests.conftest import upload


def new_id(client, **data):
    return upload(client, **data).json()["dataset_id"]


def test_get_list_and_delete(client):
    a, b = new_id(client), new_id(client, auto_clean="true")
    info = client.get(f"/api/datasets/{a}").json()
    assert info["dataset_id"] == a and info["status"] == "raw" and "preview" not in info
    listed = client.get("/api/datasets").json()["datasets"]
    assert [d["dataset_id"] for d in listed] == [b, a]
    assert client.delete(f"/api/datasets/{a}").status_code == 204
    r = client.get(f"/api/datasets/{a}")
    assert r.status_code == 404 and r.json()["error"]["code"] == "DATASET_NOT_FOUND"
    assert client.delete(f"/api/datasets/{a}").status_code == 404


def test_clean_endpoint_returns_report_and_updates_status(client):
    ds = new_id(client)
    r = client.post(f"/api/datasets/{ds}/clean")
    assert r.status_code == 200
    rep = r.json()
    assert rep["rows_before"] == 5 and rep["rows_after"] == 3
    assert rep["date_range"] == {"start": "2026-01-05", "end": "2026-01-07"}
    info = client.get(f"/api/datasets/{ds}").json()
    assert info["status"] == "clean" and info["cleaning"]["rows_after"] == 3 and info["rows"] == 3


def test_clean_twice_conflicts(client):
    ds = new_id(client)
    client.post(f"/api/datasets/{ds}/clean")
    r = client.post(f"/api/datasets/{ds}/clean")
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATASET_ALREADY_CLEANED"


def test_clean_options_are_applied(client):
    csv = b"date,amount,category\n03/04/2026,10,Food\n03/04/2026,10,Food\n"
    ds = upload(client, "x.csv", csv).json()["dataset_id"]
    rep = client.post(
        f"/api/datasets/{ds}/clean", json={"dayfirst": True, "drop_duplicates": False}
    ).json()
    assert rep["rows_after"] == 2 and rep["date_range"]["start"] == "2026-04-03"
    blank = b"date,amount,category\n2026-01-01,10,\n2026-01-02,20,Food\n"
    ds2 = upload(client, "y.csv", blank).json()["dataset_id"]
    rep2 = client.post(f"/api/datasets/{ds2}/clean", json={"default_category": "Misc"}).json()
    assert rep2["rows_after"] == 2 and rep2["fixes"]["missing_category_filled"] == 1
    prev = client.get(f"/api/datasets/{ds2}/preview").json()
    assert prev["rows"][0]["category"] == "Misc"
    ds3 = upload(client, "y.csv", blank).json()["dataset_id"]
    rep3 = client.post(f"/api/datasets/{ds3}/clean").json()
    assert rep3["rows_after"] == 1 and rep3["dropped"]["missing_category"] == 1


def test_clean_failure_keeps_dataset_raw(client):
    ds = upload(client, "x.csv", b"date,amount,category\nnope,1,Food\n").json()["dataset_id"]
    r = client.post(f"/api/datasets/{ds}/clean")
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_VALID_ROWS"
    assert client.get(f"/api/datasets/{ds}").json()["status"] == "raw"


def test_clean_unknown_dataset_and_bad_body(client):
    assert client.post("/api/datasets/nope/clean").status_code == 404
    ds = new_id(client)
    r = client.post(f"/api/datasets/{ds}/clean", json={"dayfirst": "maybe"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_preview_paging_and_state(client):
    ds = new_id(client)
    p = client.get(f"/api/datasets/{ds}/preview", params={"limit": 2, "offset": 1}).json()
    assert p["status"] == "raw" and p["total"] == 5 and len(p["rows"]) == 2
    assert p["rows"][0]["amount"] == "1,200.00"
    client.post(f"/api/datasets/{ds}/clean")
    p = client.get(f"/api/datasets/{ds}/preview").json()
    assert p["status"] == "clean" and p["total"] == 3
    assert p["rows"][0] == {
        "date": "2026-01-05",
        "amount": 12.5,
        "category": "Food",
        "description": "Lunch",
        "payment_method": "Card",
    }
    assert client.get(f"/api/datasets/{ds}/preview", params={"limit": 0}).status_code == 422
