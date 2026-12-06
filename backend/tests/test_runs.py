from backend.tests.test_workflow import decide, pay, start


def fail(client, claim_id, reason="The model timed out"):
    return client.post(f"/api/claims/{claim_id}/fail", json={"reason": reason})


def start_run(client, cap=5):
    return client.post("/api/runs", json={"cap": cap})


def test_start_run(client):
    run = start_run(client).json()
    assert run["cap"] == 5
    assert run["state"] == "running"
    assert run["todos"] == []
    assert run["summary"] is None
    assert client.get("/api/runs/latest").json() == run


def test_no_run_yet(client):
    assert client.get("/api/runs/latest").status_code == 404


def test_latest_run_is_the_newest(client):
    start_run(client, 1)
    second = start_run(client, 2).json()
    assert client.get("/api/runs/latest").json()["run_id"] == second["run_id"]


def test_update_todos_replaces_the_list(client):
    run_id = start_run(client).json()["run_id"]
    items = [{"text": f"CLM-100{n}", "state": "to_do"} for n in (1, 2, 3)]
    response = client.put(f"/api/runs/{run_id}/todos", json={"items": items})
    assert response.json()["todos"] == items
    response = client.put(f"/api/runs/{run_id}/todos", json={"items": items[:2]})
    assert response.json()["todos"] == items[:2]
    assert client.get("/api/runs/latest").json()["todos"] == items[:2]


def test_update_todos_checks_the_state_and_the_run(client):
    run_id = start_run(client).json()["run_id"]
    bad = {"items": [{"text": "CLM-1001", "state": "maybe"}]}
    assert client.put(f"/api/runs/{run_id}/todos", json=bad).status_code == 422
    assert client.put("/api/runs/nope/todos", json={"items": []}).status_code == 404


def test_finish_run(client):
    run_id = start_run(client).json()["run_id"]
    response = client.post(f"/api/runs/{run_id}/finish", json={"summary": "Done."})
    assert response.json()["state"] == "finished"
    assert response.json()["summary"] == "Done."
    assert response.json()["finished_at"] is not None
    again = client.post(f"/api/runs/{run_id}/finish", json={"summary": "Again."})
    assert again.status_code == 409
    assert (
        client.post("/api/runs/nope/finish", json={"summary": "x"}).status_code == 404
    )


def test_a_failed_claim_goes_back_in_the_queue(client):
    start(client, "CLM-1001")
    claim = fail(client, "CLM-1001").json()
    assert claim["status"] == "waiting"
    assert claim["attempts"] == 1
    assert start(client, "CLM-1001").status_code == 200
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("problem", "The model timed out")
    ]


def test_a_claim_that_fails_twice_is_left_for_a_handler(client):
    start(client, "CLM-1001")
    fail(client, "CLM-1001")
    start(client, "CLM-1001")
    claim = fail(client, "CLM-1001").json()
    assert claim["status"] == "needs_handler"
    assert claim["attempts"] == 2
    assert start(client, "CLM-1001").status_code == 409
    listed = {c["claim_id"]: c["status"] for c in client.get("/api/claims").json()}
    assert listed["CLM-1001"] == "needs_handler"


def test_only_a_claim_in_progress_can_fail(client):
    assert fail(client, "CLM-1001").status_code == 409
    start(client, "CLM-1002")
    decide(client, "CLM-1002", "approve", 1350.0)
    assert fail(client, "CLM-1002").status_code == 409
    start(client, "CLM-1001")
    decide(client, "CLM-1001", "approve", 420.0)
    assert fail(client, "CLM-1001").status_code == 409
    assert fail(client, "CLM-9999").status_code == 404


def test_a_requeued_claim_is_decided_and_paid_once(client):
    start(client, "CLM-1001")
    fail(client, "CLM-1001")
    start(client, "CLM-1001")
    assert decide(client, "CLM-1001", "approve", 420.0).status_code == 200
    assert decide(client, "CLM-1001", "approve", 420.0).status_code == 409
    assert pay(client, "CLM-1001", 420.0).status_code == 200
    assert pay(client, "CLM-1001", 420.0).status_code == 409
    assert fail(client, "CLM-1001").status_code == 409


def test_record_step_accepts_a_problem(client):
    start(client, "CLM-1001")
    body = {"kind": "problem", "content": "The tool failed"}
    assert client.post("/api/claims/CLM-1001/steps", json=body).status_code == 200
