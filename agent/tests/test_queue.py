import contextlib
import sqlite3
from contextlib import closing

from langchain_core.messages import AIMessage, ToolMessage

from agent import __main__ as cli
from agent import queue
from agent.tests.test_agent import StubModel, call, failures


def leave_waiting(database, *claim_ids):
    """Leave only the named claims waiting in the queue."""
    marks = ", ".join("?" for _ in claim_ids)
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            f"UPDATE claims SET status = 'decided' WHERE claim_id NOT IN ({marks})",  # noqa: S608
            claim_ids,
        )


def todos(*claims, state="to_do"):
    return call(
        "write_todos", items=[{"text": text, "state": state} for text in claims]
    )


def decide(claim_id, decision, payout, *extra):
    """Script a claim agent that decides one claim."""
    return [
        call("get_claim", claim_id=claim_id),
        call(
            "record_decision",
            claim_id=claim_id,
            decision=decision,
            payout=payout,
            section="Section 3, Trip Delay",
            reason="Covered.",
        ),
        *extra,
        AIMessage(content="Done."),
    ]


def approve(claim_id, payout):
    return decide(claim_id, "approve", payout, pay(claim_id, payout))


def pay(claim_id, amount):
    return call("pay_claim", claim_id=claim_id, amount=amount)


def start(*messages):
    return StubModel(messages=iter([call("list_claims"), *messages]))


def finish(summary="All done."):
    return [call("finish_run", summary=summary), AIMessage(content="Finished.")]


def try_finishing(summary="Too early."):
    return call("finish_run", summary=summary)


def claim(client, claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def run_state(client):
    return client.get("/api/runs/latest").json()


def test_the_whole_queue_is_worked(capsys, client, database):
    leave_waiting(database, "CLM-1001", "CLM-1002", "CLM-1003")
    stub = start(
        todos("CLM-1001", "CLM-1002", "CLM-1003"),
        call("work_claim", claim_id="CLM-1001"),
        *approve("CLM-1001", 420.0),
        call("work_claim", claim_id="CLM-1002"),
        *decide("CLM-1002", "approve", 1350.0),
        call("work_claim", claim_id="CLM-1003"),
        *decide("CLM-1003", "refer", 0),
        todos("CLM-1001", "CLM-1002", "CLM-1003", state="done"),
        *finish("Worked 3 claims."),
    )
    queue.work_queue(0, stub)

    assert capsys.readouterr().out.splitlines() == [
        "CLM-1001 approve $420.00, paid",
        "CLM-1002 approve $1,350.00 (payment waits for a handler's sign-off)",
        "CLM-1003 refer $0.00",
        "Worked 3 claims.",
    ]
    run = run_state(client)
    assert run["state"] == "finished"
    assert run["summary"] == "Worked 3 claims."
    assert [item["state"] for item in run["todos"]] == ["done"] * 3
    assert claim(client, "CLM-1001")["payment"]["amount"] == 420.0
    assert claim(client, "CLM-1002")["status"] == "waiting_for_sign_off"


def test_the_cap_leaves_the_rest_waiting(client, database):
    leave_waiting(database, *[f"CLM-100{n}" for n in range(1, 6)])
    stub = start(
        todos("CLM-1001", "CLM-1002"),
        call("work_claim", claim_id="CLM-1001"),
        *decide("CLM-1001", "refer", 0),
        call("work_claim", claim_id="CLM-1002"),
        *decide("CLM-1002", "refer", 0),
        call("work_claim", claim_id="CLM-1003"),
        *finish(),
    )
    queue.work_queue(2, stub)

    refusal = next(
        m for m in stub.prompts[-1] if isinstance(m, ToolMessage) and "capped" in m.text
    )
    assert "capped at 2 claims" in refusal.text
    statuses = {c["claim_id"]: c["status"] for c in client.get("/api/claims").json()}
    assert statuses["CLM-1001"] == statuses["CLM-1002"] == "decided"
    assert statuses["CLM-1003"] == statuses["CLM-1004"] == "waiting"
    assert run_state(client)["cap"] == 2


def test_a_claim_that_fails_twice_is_left_for_a_handler(capsys, client, database):
    leave_waiting(database, "CLM-1001", "CLM-1002")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        call("get_claim", claim_id="CLM-1001"),
        *failures(),
        call("work_claim", claim_id="CLM-1002"),
        *decide("CLM-1002", "refer", 0),
        call("work_claim", claim_id="CLM-1001"),
        call("get_claim", claim_id="CLM-1001"),
        *failures(),
        *finish(),
    )
    queue.work_queue(0, stub)

    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("CLM-1001 failed (back in the queue)")
    assert lines[1] == "CLM-1002 refer $0.00"
    assert lines[2].startswith("CLM-1001 failed (left for a handler)")
    failed = claim(client, "CLM-1001")
    assert failed["status"] == "needs_handler"
    assert failed["attempts"] == 2
    assert failed["decision"] is None
    assert run_state(client)["state"] == "finished"


def test_a_failed_claim_is_tried_again_and_decided_once(client, database):
    leave_waiting(database, "CLM-1001", "CLM-1002")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        call("get_claim", claim_id="CLM-1001"),
        *failures(),
        call("work_claim", claim_id="CLM-1002"),
        *decide("CLM-1002", "refer", 0),
        try_finishing(),
        call("work_claim", claim_id="CLM-1001"),
        *approve("CLM-1001", 420.0),
        *finish(),
    )
    queue.work_queue(0, stub)

    retried = claim(client, "CLM-1001")
    assert retried["status"] == "decided"
    assert retried["attempts"] == 1
    assert retried["decision"]["payout"] == 420.0
    assert retried["payment"]["amount"] == 420.0
    kinds = [s["kind"] for s in client.get("/api/claims/CLM-1001/steps").json()]
    assert kinds.count("problem") == 1


def test_a_claim_that_ends_without_a_decision_goes_back(capsys, client, database):
    leave_waiting(database, "CLM-1001")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        AIMessage(content="I could not decide."),
        call("work_claim", claim_id="CLM-1001"),
        *decide("CLM-1001", "refer", 0),
        *finish(),
    )
    queue.work_queue(0, stub)

    first = capsys.readouterr().out.splitlines()[0]
    assert "back in the queue" in first
    assert "without recording a decision" in first
    assert claim(client, "CLM-1001")["status"] == "decided"
    assert claim(client, "CLM-1001")["attempts"] == 1


def test_a_failure_after_the_decision_keeps_the_decision(capsys, client, database):
    leave_waiting(database, "CLM-1001")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        call("get_claim", claim_id="CLM-1001"),
        call(
            "record_decision",
            claim_id="CLM-1001",
            decision="approve",
            payout=420.0,
            section="Section 3, Trip Delay",
            reason="Covered.",
        ),
        *failures(),
        *finish(),
    )
    queue.work_queue(0, stub)

    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("CLM-1001 approve $420.00 (not paid): failed after")
    kept = claim(client, "CLM-1001")
    assert kept["status"] == "decided"
    assert kept["decision"]["payout"] == 420.0
    assert kept["payment"] is None
    assert kept["attempts"] == 0


def test_finishing_is_refused_while_a_claim_is_missed(client, database):
    leave_waiting(database, "CLM-1001", "CLM-1002")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        *decide("CLM-1001", "refer", 0),
        try_finishing(),
        call("work_claim", claim_id="CLM-1002"),
        *decide("CLM-1002", "refer", 0),
        *finish("Both worked."),
    )
    queue.work_queue(0, stub)

    refusals = [
        m.text
        for m in stub.prompts[-1]
        if isinstance(m, ToolMessage) and m.text.startswith("Not finished")
    ]
    assert refusals == ["Not finished: CLM-1002 still waiting. Work them first."]
    assert run_state(client)["summary"] == "Both worked."


def test_a_reply_without_finishing_still_ends_the_run(capsys, client, database):
    leave_waiting(database, "CLM-1001")
    stub = start(
        call("work_claim", claim_id="CLM-1001"),
        *decide("CLM-1001", "refer", 0),
        AIMessage(content="I worked the one claim."),
    )
    queue.work_queue(0, stub)

    assert run_state(client)["state"] == "finished"
    assert run_state(client)["summary"] == "I worked the one claim."
    assert capsys.readouterr().out.splitlines()[-1] == "I worked the one claim."


def test_the_queue_agent_sees_one_line_for_each_claim(client, database):
    leave_waiting(database, "CLM-1001")
    stub = start(
        call("work_claim", claim_id="CLM-1001"), *approve("CLM-1001", 420.0), *finish()
    )
    queue.work_queue(0, stub)

    seen = "\n".join(str(m.content) for m in stub.prompts[-1])
    assert "CLM-1001 approve $420.00, paid" in seen
    assert "get_policy" not in seen
    assert "record_decision" not in seen.replace("tool_calls", "")
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert any("record_decision" in s["content"] for s in steps)
    assert client.get("/api/claims/CLM-1002/steps").json() == []


def test_the_queue_agent_stops_if_the_model_fails(client, database):
    leave_waiting(database, "CLM-1001")
    stub = StubModel(messages=iter(failures()))
    with contextlib.suppress(TimeoutError):
        queue.work_queue(0, stub)
    assert run_state(client)["state"] == "finished"
    assert "stopped early" in run_state(client)["summary"]


def test_command_line(monkeypatch, capsys):
    runs = []
    monkeypatch.setattr(
        cli, "run", lambda claim_id, thread_id: runs.append(claim_id) or "Done."
    )
    cli.main(["CLM-1001"])
    assert runs == ["CLM-1001"]
    assert capsys.readouterr().out == "Done.\n"


def test_command_line_limit(monkeypatch):
    limits = []
    monkeypatch.setattr(cli, "work_queue", limits.append)
    cli.main([])
    cli.main(["--limit", "5"])
    assert limits == [0, 5]
