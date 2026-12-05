import json

import pytest

from backend import db

CLAIM = "/api/claims/CLM-1002"


def start(client, path=CLAIM, thread="t1"):
    return client.post(f"{path}/start", json={"thread_id": thread})


def decide(client, decision="approve", payout=500.0, thread="t1"):
    body = {
        "thread_id": thread,
        "decision": decision,
        "payout": payout,
        "section": "5. Baggage and Personal Effects",
        "reason": "The loss is covered. The documents support it.",
    }
    return client.post(f"{CLAIM}/decision", json=body)


def pay(client, amount):
    return client.post(f"{CLAIM}/payment", json={"amount": amount})


def sign_off(client, handler="HND-01"):
    return client.post(f"{CLAIM}/sign-off", json={"handler_id": handler})


def test_start_only_a_waiting_claim(client):
    assert start(client).json()["status"] == "in_progress"
    assert start(client, thread="t2").status_code == 409
    assert start(client, "/api/claims/CLM-9999").status_code == 404


def test_release(client):
    start(client)
    assert client.post(f"{CLAIM}/release", json={"thread_id": "t2"}).status_code == 409
    released = client.post(f"{CLAIM}/release", json={"thread_id": "t1"})
    assert released.json()["status"] == "waiting"
    assert client.post(f"{CLAIM}/release", json={"thread_id": "t1"}).status_code == 409


def test_steps_of_the_latest_run(client):
    def add(thread, title):
        body = {"thread_id": thread, "kind": "message", "title": title, "detail": ""}
        return client.post(f"{CLAIM}/steps", json=body)

    assert client.get(f"{CLAIM}/steps").json() == []
    start(client)
    add("t1", "old")
    client.post(f"{CLAIM}/release", json={"thread_id": "t1"})
    start(client, thread="t2")
    assert add("t1", "stale").status_code == 409
    add("t2", "first")
    add("t2", "second")
    steps = client.get(f"{CLAIM}/steps").json()
    assert [s["title"] for s in steps] == ["first", "second"]


@pytest.mark.parametrize(
    ("decision", "payout"),
    [("approve", 0), ("approve", 1150.01), ("decline", 10), ("refer", 10)],
)
def test_refused_payouts(client, decision, payout):
    start(client)
    assert decide(client, decision, payout).status_code == 409


def test_decision_needs_the_run_in_progress(client):
    assert decide(client).status_code == 409
    start(client)
    assert decide(client, thread="t2").status_code == 409
    assert decide(client).json()["status"] == "decided"
    assert decide(client).status_code == 409


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_only_an_approval_is_paid(client, decision):
    start(client)
    assert decide(client, decision, 0).json()["status"] == "decided"
    assert pay(client, 10).status_code == 409


def test_pay_at_the_limit_once(client):
    start(client)
    assert decide(client, payout=1000.00).json()["status"] == "decided"
    assert pay(client, 999.99).status_code == 409
    assert pay(client, 1000.00).json()["payment"]["amount"] == 1000
    assert pay(client, 1000.00).status_code == 409
    assert sign_off(client).status_code == 409


def test_over_the_limit_waits_for_sign_off(client):
    start(client)
    assert decide(client, payout=1000.01).json()["status"] == "awaiting_signoff"
    refused = pay(client, 1000.01)
    assert refused.status_code == 409
    assert "sign-off" in refused.json()["detail"]
    signed = sign_off(client).json()
    assert signed["status"] == "decided"
    assert signed["sign_off"]["handler_name"] == "Dana Whitfield"
    assert signed["sign_off"]["signed_off_at"]
    assert signed["payment"]["amount"] == 1000.01
    assert pay(client, 1000.01).status_code == 409
    assert sign_off(client).status_code == 409


def test_who_may_sign_off(client):
    start(client)
    decide(client, payout=1100)
    assert sign_off(client, "HND-99").status_code == 404
    with db.connect() as conn:
        handlers = db.reference(conn, "handlers")
        handlers[0]["can_approve_over_limit"] = False
        conn.execute(
            "UPDATE reference SET data = ? WHERE name = 'handlers'",
            (json.dumps(handlers),),
        )
    assert sign_off(client).status_code == 409
    assert client.get(CLAIM).json()["payment"] is None
