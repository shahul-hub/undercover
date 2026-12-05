import agent.__main__ as cli
from agent import main
from agent.tests.stubs import decide, stub


def test_works_the_queue_past_a_failure(api, monkeypatch, capsys):
    monkeypatch.setattr(cli, "waiting_claims", lambda: ["CLM-1001", "CLM-1002"])

    def run(claim_id, thread_id):
        if claim_id == "CLM-1001":
            raise RuntimeError("model down")
        return main.run(claim_id, thread_id, stub(decide("approve", 1100)))

    monkeypatch.setattr(cli, "run", run)
    assert cli.main([]) == 1
    out = capsys.readouterr().out
    assert "CLM-1001: failed: model down" in out
    assert "CLM-1002: approve $1,100.00 (awaiting_signoff)" in out


def test_one_claim(api, monkeypatch, capsys):
    monkeypatch.setattr(cli, "run", lambda claim_id, thread_id: "")
    assert cli.main(["CLM-1003"]) == 0
    assert "CLM-1003: no decision (waiting)" in capsys.readouterr().out


def test_waiting_claims(api):
    api.post("/api/claims/CLM-1001/start", json={"thread_id": "t"})
    assert cli.waiting_claims()[0] == "CLM-1002"
    assert len(cli.waiting_claims()) == 24
