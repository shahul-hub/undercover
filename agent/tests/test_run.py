import json

import pytest

from agent import main
from agent.tests.stubs import call, decide, stub
from agent.tools import claim_tools


def claim(api, claim_id="CLM-1002"):
    return api.get(f"/api/claims/{claim_id}").json()


def steps(api, claim_id="CLM-1002"):
    return api.get(f"/api/claims/{claim_id}/steps").json()


def results(api):
    return [s["detail"] for s in steps(api) if s["kind"] == "tool_result"]


def test_approve_and_pay_under_the_limit(api):
    llm = stub(decide("approve", 420), call("pay_claim", amount=420))
    assert main.run("CLM-1002", "t1", llm) == "Finished."
    assert claim(api)["status"] == "decided"
    assert claim(api)["payment"]["amount"] == 420


def test_over_the_limit_payment_is_refused(api):
    llm = stub(decide("approve", 1100), call("pay_claim", amount=1100))
    main.run("CLM-1002", "t1", llm)
    assert claim(api)["status"] == "awaiting_signoff"
    assert claim(api)["payment"] is None
    assert "sign-off" in results(api)[-1]


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_decline_and_refer(api, decision):
    main.run("CLM-1002", "t1", stub(decide(decision, 0)))
    assert claim(api)["status"] == "decided"
    assert claim(api)["decision"]["decision"] == decision


def test_a_refused_decision_can_be_corrected(api):
    main.run("CLM-1002", "t1", stub(decide("decline", 5), decide("decline", 0)))
    assert results(api)[0].startswith("Refused:")
    assert claim(api)["status"] == "decided"


def test_no_decision_leaves_the_claim_waiting(api):
    main.run("CLM-1002", "t1", stub())
    assert claim(api)["status"] == "waiting"
    assert steps(api)[-1]["kind"] == "error"


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_a_broken_run_releases_the_claim(api, error):
    class Broken(main.BaseChatModel):
        @property
        def _llm_type(self):
            return "broken"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            raise error("model down")

    with pytest.raises(error):
        main.run("CLM-1002", "t1", Broken())
    assert claim(api)["status"] == "waiting"


def test_steps_are_stored_in_order(api):
    main.run("CLM-1002", "t1", stub(call("read_claim"), decide("decline", 0)))
    assert [(s["kind"], s["title"]) for s in steps(api)] == [
        ("tool_call", "read_claim"),
        ("tool_result", "read_claim"),
        ("tool_call", "record_decision"),
        ("tool_result", "record_decision"),
        ("message", "Agent"),
    ]


def test_read_tools_leave_out_personal_details(api):
    tools = {t.name: t for t in claim_tools(api, "CLM-1002", "t1")}
    read = {
        name: json.loads(tools[name].invoke({}))
        for name in ("read_claim", "read_policy", "read_claim_history")
    }
    assert read["read_claim"]["claim_id"] == "CLM-1002"
    assert read["read_policy"]["policy_id"] == "POL-2002"
    assert read["read_claim_history"]["earlier_claims"]
    text = json.dumps(read)
    assert "date_of_birth" not in text
    assert "@example.com" not in text


def test_system_prompt(api):
    prompt = main.system_prompt(api)
    assert "UnderCover Agent instructions" in prompt
    assert "Policy Wording" in prompt


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
