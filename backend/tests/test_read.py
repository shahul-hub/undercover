import runpy

from backend import db
from backend.main import app


def test_queue(client):
    claims = client.get("/api/claims").json()
    assert [c["claim_id"] for c in claims] == [f"CLM-{n}" for n in range(1001, 1026)]
    assert {c["status"] for c in claims} == {"waiting"}


def test_claim(client):
    claim = client.get("/api/claims/CLM-1002").json()
    assert len(claim["items"]) == 6
    assert claim["decision"] is None


def test_policy(client):
    policy = client.get("/api/claims/CLM-1001/policy").json()
    assert policy["policy_id"] == "POL-2001"
    assert policy["plan"]["plan"] == "premium"
    assert policy["plan"]["trip_delay_max"] == 800


def test_history(client):
    history = client.get("/api/claims/CLM-1006/history").json()
    assert [c["claim_id"] for c in history["queue_claims"]] == ["CLM-1005"]
    assert "date_of_birth" not in str(history)


def test_unknown_claim(client):
    for path in ("", "/policy", "/history"):
        assert client.get(f"/api/claims/CLM-9999{path}").status_code == 404


def test_reference(client):
    assert "Policy Wording" in client.get("/api/policy-wording").json()["text"]
    assert "UnderCover Agent" in client.get("/api/agent/instructions").json()["text"]
    assert len(client.get("/api/handlers").json()) == 3


def test_answer_key_is_never_read(client, monkeypatch):
    read = []
    original = db._read
    monkeypatch.setattr(db, "_read", lambda name: read.append(name) or original(name))
    db.reset()
    assert read
    assert not [name for name in read if "/" in name or "\\" in name]
    assert client.get("/api/claims/CLM-1901").status_code == 404


def test_reset_command(client):
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'decided'")
    runpy.run_module("backend.reset", run_name="__main__")
    assert {c["status"] for c in client.get("/api/claims").json()} == {"waiting"}


def test_operations_follow_the_tech_stack():
    schema = app.openapi()
    for path in schema["paths"].values():
        for operation in path.values():
            assert operation["operationId"]
            assert "\n" not in operation["description"]
            assert all(p["required"] for p in operation.get("parameters", []))
    for name, model in schema["components"]["schemas"].items():
        if name.endswith("Input"):
            assert set(model["required"]) == set(model["properties"])
