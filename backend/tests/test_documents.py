from backend.tests.test_workflow import start


def read(client, claim_id, document, section):
    return client.post(
        f"/api/claims/{claim_id}/reads", json={"document": document, "section": section}
    )


def test_list_sections(client):
    sections = client.get("/api/sections").json()
    pairs = {(s["document"], s["section"]): s["title"] for s in sections}
    assert len(sections) == 26
    assert pairs[("policy_wording", 10)] == "How we work out your payment"
    assert pairs[("claims_manual", 9)] == "Repeat claims"
    assert pairs[("claims_manual", 10)] == "Meals without receipts"
    assert "text" not in sections[0]


def test_read_section_records_the_reading(client):
    start(client, "CLM-1001")
    response = read(client, "CLM-1001", "claims_manual", 9)
    assert response.status_code == 200
    assert response.json()["title"] == "Repeat claims"
    assert "12 months" in response.json()["text"]
    assert client.get("/api/claims/CLM-1001").json()["sections_read"] == [
        {"document": "claims_manual", "section": 9, "title": "Repeat claims"}
    ]


def test_reading_a_section_twice_lists_it_once(client):
    start(client, "CLM-1001")
    read(client, "CLM-1001", "policy_wording", 3)
    read(client, "CLM-1001", "claims_manual", 9)
    read(client, "CLM-1001", "policy_wording", 3)
    sections = client.get("/api/claims/CLM-1001").json()["sections_read"]
    assert [(s["document"], s["section"]) for s in sections] == [
        ("policy_wording", 3),
        ("claims_manual", 9),
    ]


def test_read_section_needs_a_claim_in_progress(client):
    assert read(client, "CLM-1001", "claims_manual", 9).status_code == 409


def test_read_section_not_found(client):
    start(client, "CLM-1001")
    assert read(client, "CLM-9999", "claims_manual", 9).status_code == 404
    assert read(client, "CLM-1001", "handbook", 1).status_code == 404
    assert read(client, "CLM-1001", "claims_manual", 99).status_code == 404
    assert read(client, "CLM-1001", "claims_manual", 0).status_code == 422
